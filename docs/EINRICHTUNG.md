# Einrichtung – Monsieur Cuisine für Home Assistant (Alpha)

🌐 [English](SETUP.md) · **Deutsch**

> **Inoffiziell.** Keine Verbindung zu Lidl, SilverCrest oder Tecpal. Nutzt die nicht
> dokumentierte Cloud-Schnittstelle der Monsieur-Cuisine-App – nur für dein **eigenes Konto**.
> Kann durch Änderungen des Herstellers jederzeit brechen. Alpha-Test – Rückmeldungen willkommen.

## Was du brauchst
- Home Assistant (aktuell), mit [HACS](https://hacs.xyz).
- Ein **Monsieur-Cuisine-Konto** und einen gekoppelten **Monsieur Cuisine Smart**.
- Einen **Browser am Computer** für die einmalige Anmeldung.
- Den kleinen **Browser-Helfer** aus `browser-helper/`. Er ist für die einmalige
  Anmeldung **nötig** – ohne ihn kommt der Anmelde-Code nicht bei Home Assistant
  an (Begründung unten).

## 1. Installation über HACS (benutzerdefiniertes Repository)
1. HACS → oben rechts **⋮** → **Benutzerdefinierte Repositorys**.
2. Repository: `https://github.com/MrVain74/ha-monsieur-cuisine`, Kategorie **Integration**, hinzufügen.
3. In HACS **„Monsieur Cuisine"** suchen und **herunterladen**.
4. **Home Assistant neu starten**.

## 2. Integration hinzufügen
1. Einstellungen → **Geräte & Dienste** → **Integration hinzufügen**.
2. Nach **„Monsieur Cuisine"** suchen und auswählen.

## 3. Bei Lidl anmelden
Es gibt genau **einen** Weg, und er läuft nach der einmaligen Installation des
Helfers ohne Klick durch.

> **Warum ein Zusatzprogramm nötig ist:** Lidl schickt den Anmelde-Code nur an
> eine fest in der Hersteller-App einkompilierte Adresse
> (`lidl-com…://login/prod`). Diese Adresse kann ein Browser nicht an Home
> Assistant weiterreichen – in Chrome nachgemessen: die Weiterleitung wird
> **stillschweigend verworfen**, die Adresse erscheint nirgends, auch nicht in
> der Adressleiste. Abfangen kann sie daher nur etwas, das *neben* der Seite
> mitlesen darf – deshalb der kleine Browser-Helfer.

1. Einmalig den **Browser-Helfer** installieren – Anleitung in
   [`../browser-helper/README.md`](../browser-helper/README.md), etwa eine Minute.
2. Wähle in Home Assistant **Cyprus (English)**. Speichere die im Einrichtungsdialog angezeigte Home-Assistant-Adresse in den Optionen des Browser-Helfers. Klicke anschließend in Home Assistant auf **Absenden**.
3. Jetzt unten auf **Website öffnen** und bei Lidl anmelden: **E-Mail, Passwort
   und Captcha** gibst du selbst ein.
4. Der Helfer übergibt den Anmelde-Code automatisch an Home Assistant. Der
   Dialog **schließt sich von allein**, das Gerät ist eingerichtet.

Der Helfer darf ausschließlich Weiterleitungen von `accounts.lidl.com` mitlesen
und sonst nichts. Passwort und Captcha bleiben vollständig bei dir und bei Lidl.

### Vorhandenes Konto auf Zypern umstellen

Behalte deinen bestehenden Integrationseintrag und wähle **Neu konfigurieren**, anschließend **Cyprus (English)**. Vergleiche einen bekannten Einkaufslisteneintrag und ein geplantes Rezept mit der Hersteller-App. Der Kalender verwendet die in Home Assistant eingestellte Zeitzone, für Zypern **Asia/Nicosia**. Englische Rezeptimporte kannst du mit **dry_run: true** als Vorschau prüfen.

## 4. Was du bekommst
- **Gerät „Monsieur Cuisine Smart"** mit:
  - **Live-Status beim Kochen** (MC Smart): Kochzustand, Betriebsart,
    Ziel-Temperatur, Stufe, Restzeit, Rezept (Name/Bild/ID) und Schritt-Nummer,
    dazu die Binärsensoren **Vorheizen** und **Waage aktiv**. Während das Gerät aus
    ist, stehen die Live-Sensoren auf „nicht verfügbar".
    *(Ist-Temperatur, Deckel und Fehlercode sind beim MC3.0 **nicht** über die
    Cloud verfügbar – siehe [Funktionsweise](FUNKTIONSWEISE.md).)*
  - Diagnose **Cloud-Verbindung** (verbunden/getrennt).
  - Sensor **Eigene Rezepte** (Anzahl).
- **Einkaufsliste** als To-do-Liste und **Wochenplaner** als Kalender aus deinem
  Konto. Einträge lassen sich abhaken, freie Einträge löschen; der Wochenplaner
  ist nur lesend.
- **Aktion „Rezept an Monsieur Cuisine senden"** (`monsieur_cuisine.send_recipe`):
  wandelt eine Rezept-Webseite (schema.org, z. B. Chefkoch/Mealie) in ein Gerät-Rezept
  mit Maschinenschritten um.

## Problemlösung
- **„Anmeldung fehlgeschlagen":** Der `code` gilt nur kurz. Den Dialog abbrechen
  und die Anmeldung neu starten.
- **Dialog bleibt bei „Website öffnen" stehen:** Der Browser-Helfer ist nicht
  installiert oder nicht aktiv – ohne ihn kommt der Code nicht an.
- **„Verbindung fehlgeschlagen":** Netz/Cloud gerade nicht erreichbar – später erneut.
- **Cloudverbindung zeigt „getrennt“, obwohl aktuelle Kochwerte eintreffen.** Vergleiche den Zeitpunkt der Gerätemeldung mit der letzten Abfrage der Cloud-Geräteliste. Beide Quellen aktualisieren sich unabhängig voneinander.

## Datenschutz
- Es werden **keine Zugangsdaten** gespeichert – nur die Sitzungs-Tokens der Cloud (im HA-Eintrag).
  Jeder Nutzer verwendet sein **eigenes Konto**. Das Captcha wird nie umgangen.

## Rezepte in Home Assistant auswählen

Öffne **Monsieur Cuisine** in der HA-Seitenleiste. Bei mehreren Konten oder Geräten wählst du das gewünschte Ziel. Suche nach einem eigenen Rezept, wähle es anhand von Titel und Bild und tippe auf **Auf dem Smart öffnen**. Bestätige am Gerät mit **Open**. Die Rückmeldung erscheint bei der Rezeptauswahl. Ist dein Telefon gerade verbunden, kannst du die Übernahme der Verbindung durch HA ausdrücklich zulassen.

Für einen neuen Entwurf füge einen Rezeptlink ein und prüfe die Vorschau. **Als Entwurf speichern** speichert die geprüfte Fassung. Ergänze das Bild im Herstellereditor und schließe das Rezept dort als privat ab.

## Rezept aus dem Teilen-Menü des iPhones prüfen

Erstelle unter iOS 17 oder neuer einen Kurzbefehl für das Teilen von URLs. In einem Wörterbuch erhält `url` die geteilte Adresse und `dry_run` den Wahrheitswert „Wahr“. Wähle in der Companion-Aktion **Aktion ausführen** den HA-Server und `monsieur_cuisine.send_recipe`. Übergib das Wörterbuch als Aktionsdaten. Bei mehreren Konten gehört die `config_entry_id` des gewünschten Kontos dazu. Mit **Ergebnis anzeigen** liest du Schritte und Warnungen vor dem Speichern. [Kurzbefehle der HA-Companion-App](https://companion.home-assistant.io/docs/integrations/siri-shortcuts/)
