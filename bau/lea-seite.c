/*
 * lea-seite: fragt die im Browser angezeigte Seite ueber die lokale
 * Entwicklerschnittstelle (127.0.0.1) ab.
 *
 *   lea-seite <port> <wartezeit_ms> abfrage   JavaScript-Ausdruck von der Standardeingabe
 *   lea-seite <port> <wartezeit_ms> oeffne    Adresse von der Standardeingabe laden
 *
 * Ausdruck und Adresse kommen ueber die Standardeingabe, damit kein Token in der
 * Prozessliste erscheint. Rueckgabe: 0 ok, 2 Browser nicht erreichbar,
 * 3 Zeitueberschreitung, 4 unerwartete Antwort.
 */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <errno.h>
#include <netinet/in.h>
#include <poll.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

#define PUFFER (1 << 20)
static long long ende_ms;

static long long jetzt(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (long long)t.tv_sec * 1000 + t.tv_nsec / 1000000;
}

static void raus(int code, const char *text) {
    fprintf(stderr, "lea-seite: %s\n", text);
    exit(code);
}

static void warte(int fd, short was) {
    struct pollfd p = {.fd = fd, .events = was};
    for (;;) {
        long long rest = ende_ms - jetzt();
        if (rest <= 0) raus(3, "Zeitueberschreitung");
        int r = poll(&p, 1, (int)rest);
        if (r > 0) return;
        if (r < 0 && errno != EINTR) raus(2, "poll");
    }
}

static int verbinde(int port) {
    int fd = socket(AF_INET, SOCK_STREAM | SOCK_NONBLOCK | SOCK_CLOEXEC, 0);
    struct sockaddr_in a = {.sin_family = AF_INET, .sin_port = htons((uint16_t)port)};
    a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (fd < 0) raus(2, "socket");
    if (connect(fd, (struct sockaddr *)&a, sizeof a) < 0) {
        if (errno != EINPROGRESS) raus(2, "Browser nicht erreichbar");
        warte(fd, POLLOUT);
        int f = 0;
        socklen_t l = sizeof f;
        getsockopt(fd, SOL_SOCKET, SO_ERROR, &f, &l);
        if (f) raus(2, "Browser nicht erreichbar");
    }
    return fd;
}

static void sende(int fd, const void *daten, size_t n) {
    const char *p = daten;
    while (n) {
        ssize_t r = send(fd, p, n, MSG_NOSIGNAL);
        if (r > 0) { p += r; n -= (size_t)r; continue; }
        if (r < 0 && errno != EAGAIN && errno != EINTR) raus(2, "Verbindung unterbrochen");
        warte(fd, POLLOUT);
    }
}

static size_t lies(int fd, char *ziel, size_t max) {
    for (;;) {
        ssize_t r = recv(fd, ziel, max, 0);
        if (r >= 0) return (size_t)r;
        if (errno != EAGAIN && errno != EINTR) raus(2, "Verbindung unterbrochen");
        warte(fd, POLLIN);
    }
}

static void lies_genau(int fd, unsigned char *ziel, size_t n) {
    while (n) {
        size_t r = lies(fd, (char *)ziel, n);
        if (!r) raus(2, "Verbindung beendet");
        ziel += r;
        n -= r;
    }
}

/* Liefert den Pfad /devtools/page/<id> der ersten normalen Seite. */
static void suche_seite(int port, char *pfad, size_t max) {
    static char b[PUFFER + 1];
    char anfrage[128];
    size_t n = 0, r;
    int fd = verbinde(port);
    snprintf(anfrage, sizeof anfrage,
             "GET /json/list HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nConnection: close\r\n\r\n", port);
    sende(fd, anfrage, strlen(anfrage));
    char *rumpf = NULL;
    size_t laenge = 0;
    while (n < PUFFER && (r = lies(fd, b + n, PUFFER - n)) > 0) {
        n += r;
        b[n] = 0;
        if (!rumpf && (rumpf = strstr(b, "\r\n\r\n"))) {
            rumpf += 4;
            char *l = strcasestr(b, "content-length:");
            if (l && l < rumpf) laenge = strtoul(l + 15, NULL, 10);
        }
        if (rumpf && laenge && n - (size_t)(rumpf - b) >= laenge) break;
    }
    close(fd);
    if (!rumpf) raus(4, "keine Antwort");
    /* Die Liste besteht aus flachen Objekten; der Typ steht jeweils im selben Objekt. */
    for (char *o = strstr(rumpf, "{"); o; o = strstr(o + 1, "\n}, {") ? strstr(o + 1, "\n}, {") + 4 : NULL) {
        char *naechstes = strstr(o + 1, "\n}, {");
        size_t len = naechstes ? (size_t)(naechstes - o) : strlen(o);
        char *typ = memmem(o, len, "\"type\": \"page\"", 14);
        char *ws = memmem(o, len, "\"webSocketDebuggerUrl\": \"ws://", 30);
        if (typ && ws) {
            char *p = strstr(ws + 30, "/devtools/");
            char *q = p ? strchr(p, '"') : NULL;
            if (p && q && (size_t)(q - p) < max) {
                memcpy(pfad, p, (size_t)(q - p));
                pfad[q - p] = 0;
                return;
            }
        }
    }
    raus(4, "keine Seite offen");
}

static size_t json_text(char *ziel, size_t max, const char *quelle, size_t n) {
    size_t z = 0;
    for (size_t i = 0; i < n; i++) {
        unsigned char c = (unsigned char)quelle[i];
        if (z + 8 >= max) raus(4, "Eingabe zu lang");
        if (c == '"' || c == '\\') { ziel[z++] = '\\'; ziel[z++] = (char)c; }
        else if (c < 0x20) z += (size_t)sprintf(ziel + z, "\\u%04x", c);
        else ziel[z++] = (char)c;
    }
    ziel[z] = 0;
    return z;
}

static void ws_sende(int fd, const char *text, size_t n) {
    unsigned char kopf[14];
    size_t k = 0;
    kopf[k++] = 0x81;
    if (n < 126) kopf[k++] = 0x80 | (unsigned char)n;
    else if (n < 65536) {
        kopf[k++] = 0x80 | 126;
        kopf[k++] = (unsigned char)(n >> 8);
        kopf[k++] = (unsigned char)n;
    } else raus(4, "Eingabe zu lang");
    /* Maske 0: erlaubt und auf der Rechnerschleife ausreichend */
    kopf[k++] = 0; kopf[k++] = 0; kopf[k++] = 0; kopf[k++] = 0;
    sende(fd, kopf, k);
    sende(fd, text, n);
}

static size_t ws_empfange(int fd, unsigned char *b, size_t max) {
    size_t n = 0;
    for (;;) {
        unsigned char k[10];
        lies_genau(fd, k, 2);
        uint64_t l = k[1] & 0x7f;
        if (l == 126) { lies_genau(fd, k + 2, 2); l = ((uint64_t)k[2] << 8) | k[3]; }
        else if (l == 127) {
            lies_genau(fd, k + 2, 8);
            l = 0;
            for (int i = 0; i < 8; i++) l = (l << 8) | k[2 + i];
        }
        if (l > max - n - 1) raus(4, "Antwort zu lang");
        lies_genau(fd, b + n, (size_t)l);
        int art = k[0] & 0x0f;
        if (art == 8) raus(2, "Verbindung beendet");
        if (art > 8) continue;
        n += (size_t)l;
        if (k[0] & 0x80) { b[n] = 0; return n; }
    }
}

int main(int argc, char **argv) {
    static char ein[60000], text[240000], nachricht[250000], pfad[256], anfrage[600];
    static unsigned char antwort[PUFFER];
    if (argc != 4) raus(4, "Aufruf: lea-seite <port> <ms> abfrage|oeffne");
    int port = atoi(argv[1]);
    ende_ms = jetzt() + atoi(argv[2]);
    size_t n = fread(ein, 1, sizeof ein - 1, stdin);
    while (n && (ein[n - 1] == '\n' || ein[n - 1] == '\r')) n--;
    json_text(text, sizeof text, ein, n);
    int oeffnen = !strcmp(argv[3], "oeffne");
    int m = oeffnen
        ? snprintf(nachricht, sizeof nachricht,
                   "{\"id\":7,\"method\":\"Page.navigate\",\"params\":{\"url\":\"%s\"}}", text)
        : snprintf(nachricht, sizeof nachricht,
                   "{\"id\":7,\"method\":\"Runtime.evaluate\",\"params\":{\"returnByValue\":true,"
                   "\"expression\":\"%s\"}}", text);
    suche_seite(port, pfad, sizeof pfad);

    int fd = verbinde(port);
    snprintf(anfrage, sizeof anfrage,
             "GET %s HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
             "Sec-WebSocket-Key: bGVhLWtpb3NrLWxvY2FsIQ==\r\nSec-WebSocket-Version: 13\r\n\r\n", pfad, port);
    sende(fd, anfrage, strlen(anfrage));
    size_t h = 0;
    char kopf[4096];
    while (h < sizeof kopf - 1) {
        lies_genau(fd, (unsigned char *)kopf + h, 1);
        kopf[++h] = 0;
        if (h > 4 && !strcmp(kopf + h - 4, "\r\n\r\n")) break;
    }
    if (strncmp(kopf, "HTTP/1.1 101", 12)) raus(4, "Verbindung abgelehnt");
    ws_sende(fd, nachricht, (size_t)m);
    for (;;) {
        ws_empfange(fd, antwort, sizeof antwort);
        char *a = (char *)antwort;
        if (!strstr(a, "\"id\":7")) continue;
        if (oeffnen) return strstr(a, "\"error\"") ? 4 : 0;
        char *w = strstr(a, "\"value\":\"");
        if (!w) raus(4, "kein Ergebnis");
        w += 9;
        char *q = strchr(w, '"');
        if (!q) raus(4, "kein Ergebnis");
        *q = 0;
        puts(w);
        return 0;
    }
}
