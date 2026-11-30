# Monsieur Cuisine Login Helper

This Chromium extension completes sign-in from Home Assistant to your Lidl account. It works with the Germany and Cyprus profiles. Chrome, Edge and Brave use the same unpacked extension folder.

## Install or update

1. Download and extract the [repository ZIP](https://github.com/MrVain74/ha-monsieur-cuisine/archive/refs/heads/main.zip).
2. Open `chrome://extensions` (Edge: `edge://extensions`). Enable **Developer mode**.
3. Select **Load unpacked** and choose the extracted **browser-helper** folder.
4. If you already use an unpacked copy, replace the contents of its original folder and press **Reload** on its extension card. If you choose a different folder, disable the old copy before loading the new one. Verify **0.3.0** in **Details**.

## Sign in

1. In Home Assistant, add or reconfigure **Monsieur Cuisine**. The setup dialog displays your Home Assistant address and lets you choose **Cyprus (English)** or **Deutschland (Deutsch)**.
2. In Chrome, open the extension's **Details → Extension options**. Copy the trusted address **from your own Home Assistant dialog**, including the port, and save it.
3. Return to the setup dialog, press **Submit**, then **Open website**. Complete the Lidl sign-in. You can disable the extension after setup and re-enable it for a future sign-in.
4. If the extension opens its options during sign-in, check the saved address against the setup dialog, then start a fresh sign-in.

The extension uses `webRequest` on `https://accounts.lidl.com/*` and local storage for the chosen Home Assistant address. Only its fixed Monsieur Cuisine callback path can receive the short-lived sign-in response. The extension does not store sign-in codes, account credentials or cookies.

## Deutsch

Öffne `chrome://extensions`, aktiviere den Entwicklermodus und lade den entpackten Ordner **browser-helper**. Für ein Update im selben Ordner die Dateien ersetzen und auf der Erweiterung **Neu laden** klicken. Prüfe unter **Details** die Version **0.3.0**. Übernimm unter **Erweiterungsoptionen** die Home-Assistant-Adresse aus deinem eigenen Einrichtungsdialog und speichere sie. Wähle in Home Assistant deine Lidl-Kontoregion und starte die Anmeldung.
