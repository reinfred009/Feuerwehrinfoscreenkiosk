// Bestaetigt Cookie-Abfragen, auch in eingebetteten fremden Webseiten. Der Infoscreen laedt
// solche Seiten abgeschottet und ohne Bedienung: Niemand kann dort klicken, und die Zustimmung
// wird oft nicht gespeichert. Darum laeuft das Skript bei jedem Laden neu.
//
// Vorsicht ist wichtiger als Vollstaendigkeit: Ein Knopf wird nur gedrueckt, wenn er zu einem
// bekannten Cookie-Hinweis gehoert oder sein Fenster erkennbar von Cookies handelt. Knoepfe des
// Infoscreens selbst (zum Beispiel zu einem Einsatz) bleiben unberuehrt.
(() => {
  "use strict";
  const DAUER = 120000;      // danach nicht mehr suchen, der Bildschirm laeuft oft tagelang
  const PAUSE = 400;         // hoechstens so oft suchen, schont die langsame CPU

  // Verbreitete Cookie-Hinweise mit fester Kennung ihres Zustimmen-Knopfs
  const BEKANNT = [
    "#onetrust-accept-btn-handler",
    "#CybotCookiebotDialogBodyLevelButtonLevelOptinAllowAll", "#CybotCookiebotDialogBodyButtonAccept",
    "[data-testid='uc-accept-all-button']", "#usercentrics-cmp-ui button#accept",
    ".brlbs-btn-accept-all", "._brlbs-btn-accept-all", "a[data-cookie-accept-all]",
    ".cmplz-accept", "#cn-accept-cookie", ".cky-btn-accept", "#cookie_action_close_header", "#wt-cli-accept-all-btn",
    "#cmpwelcomebtnyes", "#cmpbntyestxt", ".cmpboxbtnyes",
    "#didomi-notice-agree-button", ".qc-cmp2-summary-buttons button[mode='primary']", "button.sp_choice_type_11",
    "#truste-consent-button", ".osano-cm-accept-all", ".cc-window .cc-allow", ".cc-window .cc-accept-all",
    ".klaro .cm-btn-accept-all", ".ccm--save-settings[data-full-consent='true']", ".iubenda-cs-accept-btn",
    "[data-tid='banner-accept']", ".moove-gdpr-infobar-allow-all", "#cc-main [data-role='all']", "#c-p-bn",
    "#axeptio_btn_acceptAll", "#tarteaucitronPersonalize2", "#L2AGLb", "form[action*='consent.google'] button[aria-label*='kzeptieren']",
    "[data-cookiebanner='accept_button']", ".js-accept-all-cookies", "#cookiescript_accept", "#ccc-recommended-settings",
    "#hs-eu-confirmation-button", ".t3js-cookie-accept-all", "#cookie-accept-all", "#accept-all-cookies"
  ].join(",");

  // Behaelter, die fast immer ein Cookie-Hinweis sind
  const BEHAELTER = /cookie|consent|cmp[-_]|gdpr|dsgvo|datenschutzhinweis|privacy[-_]?(banner|notice|popup)/i;
  const THEMA = /cookie|einwilligung|datenschutz|privatsph|tracking|consent|privacy/i;
  // Vollstaendige Beschriftungen, bevorzugte zuerst
  const ALLES = /^(ja,? )?(ich )?(stimme )?(alle[ns]?|sämtliche)( cookies?| dienste[n]?| optionale[n]?( cookies)?| externen? (medien|inhalte)?)?( und (schließen|fortfahren|weiter))? ?(akzeptieren|zulassen|erlauben|annehmen|auswählen und (bestätigen|speichern)|zustimmen|zu)?( und (schließen|fortfahren|weiter|speichern))?$|^(accept|allow|agree to|enable) all( cookies)?( (and|&) (close|continue))?$|^zustimmen und (weiter|schließen|fortfahren)$|^(tout accepter|accetta tutti?|accetta tutto|aceptar todo)$/i;
  const EINFACH = /^(ja,? )?(cookies? )?(akzeptieren|zustimmen|erlauben|zulassen|annehmen|einverstanden|verstanden|ich stimme zu|ich akzeptiere|ok(ay)?|alles klar|bestätigen|accept|accept cookies|agree|i agree|i accept|got it|allow|allow cookies)( und (schließen|weiter))?[.!]?$/i;
  const NIE = /ablehnen|nur (notwendige|essenzielle|erforderliche)|einstellung|mehr (erfahren|info)|reject|decline|necessary|manage|settings|impressum/i;

  const eigene = (typeof leaEigeneTexte === "undefined" ? [] : leaEigeneTexte).map(t => t.trim().toLowerCase()).filter(Boolean);
  const beginn = Date.now();
  const erledigt = new WeakSet();
  let geplant = false, klicks = 0;

  // Laedt sich die Seite nach dem Zustimmen selbst neu und fragt dann wieder, wurde die Zustimmung
  // nicht gespeichert. Noch ein Klick ergaebe eine Endlosschleife: dann nur ausblenden.
  const start = performance.getEntriesByType("navigation")[0];
  const ohneAnker = a => String(a).split("#")[0];
  const neuGeladen = (start && start.type === "reload") || ohneAnker(document.referrer) === ohneAnker(location.href);

  function* wurzeln(w) { // Dokument und alle offenen oder geschlossenen Schattenbereiche
    yield w;
    for (const e of w.querySelectorAll("*")) {
      if (!e.localName.includes("-") && e.localName !== "div" && e.localName !== "aside") continue;
      const s = e.shadowRoot || (globalThis.chrome?.dom?.openOrClosedShadowRoot?.(e) ?? null);
      if (s) yield* wurzeln(s);
    }
  }

  const beschriftung = e => (e.innerText || e.value || e.getAttribute("aria-label") || e.title || "").replace(/\s+/g, " ").trim();
  const kennung = e => `${e.id || ""} ${typeof e.className === "string" ? e.className : ""} ${e.getAttribute?.("aria-label") || ""}`;

  function sichtbar(e) {
    const r = e.getBoundingClientRect();
    if (r.width < 8 || r.height < 8) return false;
    const s = getComputedStyle(e);
    return s.visibility !== "hidden" && s.display !== "none" && Number(s.opacity) > 0.05;
  }

  // Sucht vom Knopf aus nach aussen das Fenster, zu dem er gehoert. Das erste schwebende Fenster
  // entscheidet: Handelt es nicht von Cookies, wird der Knopf nicht angefasst.
  function hinweisfenster(e, eindeutig) {
    for (let n = e.parentNode, tiefe = 0; n && tiefe < 16; tiefe++) {
      if (n instanceof ShadowRoot) { n = n.host; continue; }
      if (!(n instanceof Element) || n === document.body || n === document.documentElement) return null;
      const text = (n.innerText || n.textContent || "").slice(0, 5000);
      const benannt = BEHAELTER.test(kennung(n));
      const schwebt = getComputedStyle(n).position === "fixed" || n.matches("dialog, [role=dialog], [role=alertdialog], [aria-modal=true]");
      if (benannt && THEMA.test(text)) return n;
      if (schwebt) {
        const r = n.getBoundingClientRect();
        const vollbild = r.width >= innerWidth * 0.95 && r.height >= innerHeight * 0.95;
        // Im Infoscreen selbst nur Fenster, die ausdruecklich von Cookies sprechen und nicht alles bedecken
        if (window === window.top) return /cookie/i.test(text) && !vollbild ? n : null;
        if (text.length >= 5000) return null;
        return (eindeutig ? THEMA : /cookie|consent|einwilligung/i).test(text) ? n : null;
      }
      n = n.parentNode;
    }
    return null;
  }

  function ausblenden(e) {
    e.style.setProperty("display", "none", "important");
    // Leere Abdunkelung hinter dem Hinweis mit entfernen
    for (const d of document.querySelectorAll("body > div, body > div > div")) {
      if (BEHAELTER.test(kennung(d)) && getComputedStyle(d).position === "fixed" && !d.innerText.trim()) d.style.setProperty("display", "none", "important");
    }
    for (const w of [document.documentElement, document.body]) {
      if (w && getComputedStyle(w).overflow === "hidden") w.style.setProperty("overflow", "auto", "important");
    }
  }

  function druecken(e, fenster) {
    if (erledigt.has(e) || klicks >= 6) return false;
    erledigt.add(e);
    klicks++;
    const huelle = fenster || e.closest("[id],[class]") || e;
    if (neuGeladen) { ausblenden(huelle); return true; }
    e.click();
    // Abgeschottete Seiten duerfen nichts speichern. Scheitert ihr Hinweis daran und bleibt
    // stehen, wird er ausgeblendet.
    setTimeout(() => { if (e.isConnected && sichtbar(e)) ausblenden(huelle); }, 2500);
    return true;
  }

  function suchen() {
    geplant = false;
    const kandidaten = [];
    for (const w of wurzeln(document)) {
      for (const e of w.querySelectorAll(BEKANNT)) if (sichtbar(e) && druecken(e, hinweisfenster(e, true))) return;
      for (const e of w.querySelectorAll("button, a, [role=button], input[type=button], input[type=submit]")) {
        if (erledigt.has(e)) continue;
        const t = beschriftung(e);
        if (!t || t.length > 60 || NIE.test(t)) continue;
        const rang = eigene.includes(t.toLowerCase()) ? 0 : ALLES.test(t) ? 1 : EINFACH.test(t) ? 2 : 9;
        if (rang < 9) kandidaten.push([rang, e]);
      }
    }
    kandidaten.sort((a, b) => a[0] - b[0]);
    for (const [rang, e] of kandidaten) {
      if (!sichtbar(e)) continue;
      const fenster = hinweisfenster(e, rang < 2);
      if ((fenster || rang === 0) && druecken(e, fenster)) return;
    }
  }

  function planen() {
    if (geplant || Date.now() - beginn > DAUER) return;
    geplant = true;
    setTimeout(suchen, PAUSE);
  }

  const beobachter = new MutationObserver(planen);
  beobachter.observe(document.documentElement, { childList: true, subtree: true, attributes: true, attributeFilter: ["class", "style", "hidden", "open"] });
  setTimeout(() => beobachter.disconnect(), DAUER);
  suchen();
  // Schattenbereiche melden Aenderungen nicht nach aussen: in den ersten Sekunden zusaetzlich nachsehen
  for (const s of [1, 2, 4, 7, 12, 20, 40, 80]) setTimeout(planen, s * 1000);
})();
