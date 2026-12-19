"""Guests' pages in their language: English, German, French, Romanian.

The English text is the key. `t(lang, text, **values)` returns the translation (or the English
when there is none) with {placeholders} filled in. Templates use `{% t "…" %}` (guestmedia
template tag `guest_i18n`); the guest page and tablet view get the dictionary of their language
as JSON and use `T("…", {…})` the same way.

A person's language is `Person.language`; empty means their browser's language when it is one
of these, else English. Staff pages stay in English.
"""

import re

LANGUAGES = [("en", "English"), ("de", "Deutsch"), ("fr", "Français"), ("ro", "Română")]
CODES = [code for code, _ in LANGUAGES]

T = {
    # ---------- guest page ----------
    "Hi {name}": {"de": "Hallo {name}", "fr": "Bonjour {name}", "ro": "Bună, {name}"},
    "Pick the pictures and videos for your part.": {
        "de": "Wähle die Bilder und Videos für deinen Teil aus.",
        "fr": "Choisis les photos et vidéos pour ton intervention.",
        "ro": "Alege pozele și videoclipurile pentru partea ta.",
    },
    "Open my tablet": {"de": "Mein Tablet öffnen", "fr": "Ouvrir ma tablette", "ro": "Deschide tableta mea"},
    "Tips: learn how to use the tablet at the pulpit →": {
        "de": "Tipps: so bedienst du das Tablet am Pult →",
        "fr": "Astuces : comment utiliser la tablette au pupitre →",
        "ro": "Sfaturi: cum folosești tableta de la amvon →",
    },
    "Change my PIN": {"de": "Meine PIN ändern", "fr": "Changer mon code PIN", "ro": "Schimbă PIN-ul"},
    "Sign out this phone? You will need your PIN to open your set again.": {
        "de": "Dieses Telefon abmelden? Du brauchst dann deine PIN, um deine Auswahl wieder zu öffnen.",
        "fr": "Déconnecter ce téléphone ? Il te faudra ton code PIN pour rouvrir ta sélection.",
        "ro": "Deconectezi acest telefon? Vei avea nevoie de PIN ca să-ți deschizi din nou setul.",
    },
    "Not your phone? Sign out here": {
        "de": "Nicht dein Telefon? Hier abmelden",
        "fr": "Pas ton téléphone ? Se déconnecter ici",
        "ro": "Nu e telefonul tău? Deconectează-te aici",
    },
    "Event": {"de": "Veranstaltung", "fr": "Événement", "ro": "Eveniment"},
    "Language": {"de": "Sprache", "fr": "Langue", "ro": "Limba"},
    "Sections": {"de": "Bereiche", "fr": "Sections", "ro": "Secțiuni"},
    "My set": {"de": "Meine Auswahl", "fr": "Ma sélection", "ro": "Setul meu"},
    "Upload": {"de": "Hochladen", "fr": "Envoyer", "ro": "Încarcă"},
    "Library": {"de": "Bibliothek", "fr": "Bibliothèque", "ro": "Bibliotecă"},
    "Favorites": {"de": "Favoriten", "fr": "Favoris", "ro": "Favorite"},
    "Your set for this event, in the order you'll show it.": {
        "de": "Deine Auswahl für diese Veranstaltung, in der Reihenfolge, in der du sie zeigst.",
        "fr": "Ta sélection pour cet événement, dans l'ordre où tu la montreras.",
        "ro": "Setul tău pentru acest eveniment, în ordinea în care îl vei arăta.",
    },
    "Use it": {"de": "Übernehmen", "fr": "L'utiliser", "ro": "Folosește-l"},
    "Nothing here yet. Upload your own files or pick from the library.": {
        "de": "Noch nichts hier. Lade eigene Dateien hoch oder wähle aus der Bibliothek.",
        "fr": "Rien ici pour l'instant. Envoie tes fichiers ou choisis dans la bibliothèque.",
        "ro": "Încă nimic aici. Încarcă fișierele tale sau alege din bibliotecă.",
    },
    "Choose photos, videos or music": {
        "de": "Fotos, Videos oder Musik auswählen",
        "fr": "Choisir des photos, vidéos ou musiques",
        "ro": "Alege poze, videoclipuri sau muzică",
    },
    "From your phone's gallery": {
        "de": "Aus der Galerie deines Telefons",
        "fr": "Depuis la galerie de ton téléphone",
        "ro": "Din galeria telefonului",
    },
    "Large videos keep uploading if the Wi-Fi drops; keep this page open. New files go to your set and are checked by the production team before they can be shown.": {
        "de": "Große Videos laden weiter, auch wenn das WLAN kurz weg ist; lass diese Seite offen. Neue Dateien kommen in deine Auswahl und werden vom Technik-Team geprüft, bevor sie gezeigt werden können.",
        "fr": "Les grandes vidéos continuent de s'envoyer si le Wi-Fi coupe ; garde cette page ouverte. Les nouveaux fichiers vont dans ta sélection et sont vérifiés par l'équipe technique avant de pouvoir être montrés.",
        "ro": "Videoclipurile mari continuă să se încarce dacă se întrerupe Wi-Fi-ul; ține pagina deschisă. Fișierele noi intră în setul tău și sunt verificate de echipa tehnică înainte de a putea fi arătate.",
    },
    "All": {"de": "Alle", "fr": "Tout", "ro": "Toate"},
    "This event": {"de": "Diese Veranstaltung", "fr": "Cet événement", "ro": "Acest eveniment"},
    "Earlier events": {"de": "Frühere Veranstaltungen", "fr": "Événements précédents", "ro": "Evenimente anterioare"},
    "My uploads": {"de": "Meine Uploads", "fr": "Mes envois", "ro": "Încărcările mele"},
    "Shared": {"de": "Geteilt", "fr": "Partagés", "ro": "Partajate"},
    "Nothing to pick here.": {"de": "Hier gibt es nichts auszuwählen.", "fr": "Rien à choisir ici.", "ro": "Nimic de ales aici."},
    "Your favorites stay here for every event. Tap ♡ on a picture to add it; select some to put them in your set.": {
        "de": "Deine Favoriten bleiben hier für jede Veranstaltung. Tippe ♡ auf einem Bild, um es hinzuzufügen; wähle welche aus, um sie in deine Auswahl zu legen.",
        "fr": "Tes favoris restent ici pour chaque événement. Touche ♡ sur une photo pour l'ajouter ; sélectionnes-en pour les mettre dans ta sélection.",
        "ro": "Favoritele tale rămân aici pentru fiecare eveniment. Atinge ♡ pe o poză ca s-o adaugi; selectează câteva ca să le pui în set.",
    },
    "No favorites yet. Tap ♡ on a picture in the library or in your set.": {
        "de": "Noch keine Favoriten. Tippe ♡ auf einem Bild in der Bibliothek oder in deiner Auswahl.",
        "fr": "Pas encore de favoris. Touche ♡ sur une photo de la bibliothèque ou de ta sélection.",
        "ro": "Încă nu ai favorite. Atinge ♡ pe o poză din bibliotecă sau din set.",
    },
    "Done": {"de": "Fertig", "fr": "Terminé", "ro": "Gata"},
    "Name, e.g. Baptism": {"de": "Name, z. B. Taufe", "fr": "Nom, p. ex. Baptême", "ro": "Nume, de ex. Botez"},
    "Marker name": {"de": "Name der Marke", "fr": "Nom du repère", "ro": "Numele reperului"},
    "Time (minutes:seconds)": {"de": "Zeit (Minuten:Sekunden)", "fr": "Temps (minutes:secondes)", "ro": "Timp (minute:secunde)"},
    "Add": {"de": "Hinzufügen", "fr": "Ajouter", "ro": "Adaugă"},
    "You aren't in an upcoming event yet. As soon as the production team adds you, this same link opens your set: keep it.": {
        "de": "Du bist noch bei keiner kommenden Veranstaltung eingetragen. Sobald das Technik-Team dich hinzufügt, öffnet dieser Link deine Auswahl: bewahre ihn auf.",
        "fr": "Tu n'es pas encore inscrit à un prochain événement. Dès que l'équipe technique t'ajoute, ce même lien ouvre ta sélection : garde-le.",
        "ro": "Încă nu ești adăugat la un eveniment viitor. Imediat ce echipa tehnică te adaugă, același link îți deschide setul: păstrează-l.",
    },
    # ---------- guest page (script) ----------
    "Previous": {"de": "Zurück", "fr": "Précédent", "ro": "Înapoi"},
    "Next": {"de": "Weiter", "fr": "Suivant", "ro": "Înainte"},
    "Close": {"de": "Schließen", "fr": "Fermer", "ro": "Închide"},
    "This file could not be processed.": {
        "de": "Diese Datei konnte nicht verarbeitet werden.",
        "fr": "Ce fichier n'a pas pu être traité.",
        "ro": "Acest fișier nu a putut fi procesat.",
    },
    "Still being prepared… try again in a moment.": {
        "de": "Wird noch vorbereitet… versuch es gleich noch einmal.",
        "fr": "En cours de préparation… réessaie dans un instant.",
        "ro": "Încă se pregătește… încearcă din nou imediat.",
    },
    "Processing…": {"de": "Wird verarbeitet…", "fr": "Traitement…", "ro": "Se procesează…"},
    "Could not be processed": {"de": "Konnte nicht verarbeitet werden", "fr": "N'a pas pu être traité", "ro": "Nu a putut fi procesat"},
    "Waiting for approval": {"de": "Wartet auf Freigabe", "fr": "En attente de validation", "ro": "Așteaptă aprobarea"},
    "Not approved": {"de": "Nicht freigegeben", "fr": "Non validé", "ro": "Neaprobat"},
    "View {name} full screen": {"de": "{name} im Vollbild ansehen", "fr": "Voir {name} en plein écran", "ro": "Vezi {name} pe tot ecranul"},
    "Your upload": {"de": "Dein Upload", "fr": "Ton envoi", "ro": "Încărcat de tine"},
    "From {name}": {"de": "Von {name}", "fr": "De {name}", "ro": "De la {name}"},
    "{n} marker": {"de": "{n} Marke", "fr": "{n} repère", "ro": "{n} reper"},
    "{n} markers": {"de": "{n} Marken", "fr": "{n} repères", "ro": "{n} repere"},
    "Less": {"de": "Weniger", "fr": "Moins", "ro": "Mai puțin"},
    "Options": {"de": "Optionen", "fr": "Options", "ro": "Opțiuni"},
    "Drag to change the order": {"de": "Ziehen, um die Reihenfolge zu ändern", "fr": "Glisser pour changer l'ordre", "ro": "Trage ca să schimbi ordinea"},
    "Move {name} (position {pos} of {total}): drag, or use the arrow keys": {
        "de": "{name} verschieben (Position {pos} von {total}): ziehen oder Pfeiltasten",
        "fr": "Déplacer {name} (position {pos} sur {total}) : glisser, ou flèches du clavier",
        "ro": "Mută {name} (poziția {pos} din {total}): trage sau folosește săgețile",
    },
    "Remove from my set": {"de": "Aus meiner Auswahl entfernen", "fr": "Retirer de ma sélection", "ro": "Scoate din set"},
    "Remove {name} from my set": {"de": "{name} aus meiner Auswahl entfernen", "fr": "Retirer {name} de ma sélection", "ro": "Scoate {name} din set"},
    "Start points the operator can jump to:": {
        "de": "Startpunkte, zu denen die Technik springen kann:",
        "fr": "Points de départ où la régie peut sauter :",
        "ro": "Puncte de start la care operatorul poate sări:",
    },
    "Remove marker {name}": {"de": "Marke {name} entfernen", "fr": "Retirer le repère {name}", "ro": "Șterge reperul {name}"},
    "None yet.": {"de": "Noch keine.", "fr": "Aucun pour l'instant.", "ro": "Încă niciunul."},
    "Marker {time}": {"de": "Marke {time}", "fr": "Repère {time}", "ro": "Reper {time}"},
    "Add marker here (at the player’s current time)": {
        "de": "Marke hier setzen (an der aktuellen Stelle des Players)",
        "fr": "Ajouter un repère ici (au moment actuel du lecteur)",
        "ro": "Adaugă reper aici (la momentul curent din player)",
    },
    "Name for {time}, then Add": {"de": "Name für {time}, dann Hinzufügen", "fr": "Nom pour {time}, puis Ajouter", "ro": "Nume pentru {time}, apoi Adaugă"},
    "Keep private (other guests can’t pick it)": {
        "de": "Privat halten (andere Gäste können es nicht auswählen)",
        "fr": "Garder privé (les autres invités ne peuvent pas le choisir)",
        "ro": "Păstrează privat (ceilalți invitați nu-l pot alege)",
    },
    "Move up": {"de": "Nach oben", "fr": "Monter", "ro": "Mută în sus"},
    "Move down": {"de": "Nach unten", "fr": "Descendre", "ro": "Mută în jos"},
    "Remove from favorites": {"de": "Aus Favoriten entfernen", "fr": "Retirer des favoris", "ro": "Scoate de la favorite"},
    "Add to favorites": {"de": "Zu Favoriten hinzufügen", "fr": "Ajouter aux favoris", "ro": "Adaugă la favorite"},
    "Remove {name} from favorites": {"de": "{name} aus Favoriten entfernen", "fr": "Retirer {name} des favoris", "ro": "Scoate {name} de la favorite"},
    "Add {name} to favorites": {"de": "{name} zu Favoriten hinzufügen", "fr": "Ajouter {name} aux favoris", "ro": "Adaugă {name} la favorite"},
    "Removed “{name}”": {"de": "„{name}“ entfernt", "fr": "« {name} » retiré", "ro": "„{name}” a fost scos"},
    "Undo": {"de": "Rückgängig", "fr": "Annuler", "ro": "Anulează"},
    "Clip": {"de": "Ausschnitt", "fr": "Extrait", "ro": "Fragment"},
    "end": {"de": "Ende", "fr": "fin", "ro": "final"},
    "then fades out": {"de": "dann ausblenden", "fr": "puis fondu", "ro": "apoi dispare treptat"},
    "then holds": {"de": "dann anhalten", "fr": "puis reste figé", "ro": "apoi rămâne oprit"},
    "This clip": {"de": "Dieser Ausschnitt", "fr": "Cet extrait", "ro": "Acest fragment"},
    "Play only a part (mark in / mark out)": {
        "de": "Nur einen Teil abspielen (Start- und Endmarke)",
        "fr": "Ne jouer qu'une partie (début / fin)",
        "ro": "Redă doar o parte (început / sfârșit)",
    },
    "Mark in (minutes:seconds)": {"de": "Startmarke (Minuten:Sekunden)", "fr": "Début (minutes:secondes)", "ro": "Început (minute:secunde)"},
    "Mark out (minutes:seconds)": {"de": "Endmarke (Minuten:Sekunden)", "fr": "Fin (minutes:secondes)", "ro": "Sfârșit (minute:secunde)"},
    "Clip name": {"de": "Name des Ausschnitts", "fr": "Nom de l'extrait", "ro": "Numele fragmentului"},
    "At the mark out": {"de": "An der Endmarke", "fr": "À la fin", "ro": "La sfârșit"},
    "At the mark out: hold the last frame": {
        "de": "An der Endmarke: letztes Bild stehen lassen",
        "fr": "À la fin : garder la dernière image",
        "ro": "La sfârșit: rămâne ultimul cadru",
    },
    "At the mark out: fade to the background": {
        "de": "An der Endmarke: zum Hintergrund überblenden",
        "fr": "À la fin : fondu vers le fond",
        "ro": "La sfârșit: trece la fundal",
    },
    "Mark in": {"de": "Start", "fr": "Début", "ro": "Început"},
    "Mark in here": {"de": "Start hier", "fr": "Début ici", "ro": "Început aici"},
    "Mark out": {"de": "Ende", "fr": "Fin", "ro": "Sfârșit"},
    "Mark out here": {"de": "Ende hier", "fr": "Fin ici", "ro": "Sfârșit aici"},
    "Jump the player to:": {"de": "Player springen zu:", "fr": "Aller dans le lecteur à :", "ro": "Sari în player la:"},
    "Save clip": {"de": "Ausschnitt speichern", "fr": "Enregistrer l'extrait", "ro": "Salvează fragmentul"},
    "Make this a clip": {"de": "Als Ausschnitt speichern", "fr": "En faire un extrait", "ro": "Fă din el un fragment"},
    "Add as another clip": {"de": "Als weiteren Ausschnitt hinzufügen", "fr": "Ajouter comme autre extrait", "ro": "Adaugă ca alt fragment"},
    "Keeps this entry and adds the video once more with these marks, right after it": {
        "de": "Behält diesen Eintrag und fügt das Video direkt danach noch einmal mit diesen Marken hinzu",
        "fr": "Garde cette entrée et ajoute la vidéo une fois de plus avec ces repères, juste après",
        "ro": "Păstrează această intrare și adaugă videoclipul încă o dată, cu aceste repere, imediat după",
    },
    "Whole video again": {"de": "Wieder ganzes Video", "fr": "Toute la vidéo", "ro": "Din nou tot videoclipul"},
    "In my set": {"de": "In meiner Auswahl", "fr": "Dans ma sélection", "ro": "În setul meu"},
    "Select {name} from {owner}": {"de": "{name} von {owner} auswählen", "fr": "Sélectionner {name} de {owner}", "ro": "Selectează {name} de la {owner}"},
    "Deselect {name} from {owner}": {"de": "{name} von {owner} abwählen", "fr": "Désélectionner {name} de {owner}", "ro": "Deselectează {name} de la {owner}"},
    "Add {n} to my set": {"de": "{n} zu meiner Auswahl hinzufügen", "fr": "Ajouter {n} à ma sélection", "ro": "Adaugă {n} în set"},
    "Select files to add": {"de": "Dateien zum Hinzufügen auswählen", "fr": "Sélectionne des fichiers à ajouter", "ro": "Selectează fișiere de adăugat"},
    "Start from your set of {label} ({count} file)?": {
        "de": "Mit deiner Auswahl von {label} beginnen ({count} Datei)?",
        "fr": "Repartir de ta sélection de {label} ({count} fichier) ?",
        "ro": "Pornești de la setul de la {label} ({count} fișier)?",
    },
    "Start from your set of {label} ({count} files)?": {
        "de": "Mit deiner Auswahl von {label} beginnen ({count} Dateien)?",
        "fr": "Repartir de ta sélection de {label} ({count} fichiers) ?",
        "ro": "Pornești de la setul de la {label} ({count} fișiere)?",
    },
    "Starting…": {"de": "Startet…", "fr": "Démarrage…", "ro": "Pornește…"},
    "Too large (limit {mb} MB).": {"de": "Zu groß (Grenze {mb} MB).", "fr": "Trop grand (limite {mb} Mo).", "ro": "Prea mare (limita {mb} MB)."},
    "This file is empty. If it is in iCloud or another cloud, download it to your phone first.": {
        "de": "Diese Datei ist leer. Wenn sie in iCloud oder einer anderen Cloud liegt, lade sie zuerst auf dein Telefon.",
        "fr": "Ce fichier est vide. S'il est dans iCloud ou un autre cloud, télécharge-le d'abord sur ton téléphone.",
        "ro": "Fișierul este gol. Dacă e în iCloud sau alt cloud, descarcă-l mai întâi pe telefon.",
    },
    "Upload stopped. Pick the file again to continue where it stopped. ({why})": {
        "de": "Upload angehalten. Wähle die Datei noch einmal, um dort weiterzumachen. ({why})",
        "fr": "Envoi interrompu. Choisis à nouveau le fichier pour reprendre où il s'est arrêté. ({why})",
        "ro": "Încărcarea s-a oprit. Alege din nou fișierul ca să continui de unde a rămas. ({why})",
    },
    "Uploaded. It is in your set and will be checked by the team.": {
        "de": "Hochgeladen. Es ist in deiner Auswahl und wird vom Team geprüft.",
        "fr": "Envoyé. Il est dans ta sélection et sera vérifié par l'équipe.",
        "ro": "Încărcat. Este în setul tău și va fi verificat de echipă.",
    },
    "Resuming…": {"de": "Wird fortgesetzt…", "fr": "Reprise…", "ro": "Se reia…"},
    # ---------- guest tablet view ----------
    "vMix PC offline · practice": {"de": "vMix-PC offline · Übung", "fr": "PC vMix hors ligne · entraînement", "ro": "PC-ul vMix offline · exercițiu"},
    "Not your event right now · practice": {"de": "Gerade nicht deine Veranstaltung · Übung", "fr": "Pas ton événement en ce moment · entraînement", "ro": "Nu e evenimentul tău acum · exercițiu"},
    "You control the screen": {"de": "Du steuerst den Bildschirm", "fr": "Tu contrôles l'écran", "ro": "Tu controlezi ecranul"},
    "Waiting for the desk… (cancel)": {"de": "Warte auf die Technik… (abbrechen)", "fr": "En attente de la régie… (annuler)", "ro": "Se așteaptă regia… (anulează)"},
    "Ask for access": {"de": "Zugriff anfragen", "fr": "Demander l'accès", "ro": "Cere acces"},
    "Previous page": {"de": "Vorherige Seite", "fr": "Page précédente", "ro": "Pagina anterioară"},
    "Next page": {"de": "Nächste Seite", "fr": "Page suivante", "ro": "Pagina următoare"},
    "Page": {"de": "Seite", "fr": "Page", "ro": "Pagina"},
    "Page {n}": {"de": "Seite {n}", "fr": "Page {n}", "ro": "Pagina {n}"},
    "Page {n} of {total}": {"de": "Seite {n} von {total}", "fr": "Page {n} sur {total}", "ro": "Pagina {n} din {total}"},
    "Tap {ask} when it's your turn; the production desk turns it green.": {
        "de": "Tippe auf {ask}, wenn du dran bist; die Technik schaltet es grün.",
        "fr": "Touche {ask} quand c'est ton tour ; la régie le passe au vert.",
        "ro": "Atinge {ask} când îți vine rândul; regia îl face verde.",
    },
    "Files per page": {"de": "Dateien pro Seite", "fr": "Fichiers par page", "ro": "Fișiere pe pagină"},
    "{n} per page": {"de": "{n} pro Seite", "fr": "{n} par page", "ro": "{n} pe pagină"},
    "Loading…": {"de": "Wird geladen…", "fr": "Chargement…", "ro": "Se încarcă…"},
    "← My set": {"de": "← Meine Auswahl", "fr": "← Ma sélection", "ro": "← Setul meu"},
    "Your taps go to the projector. Only your own files; the production desk can take over at any time.": {
        "de": "Deine Eingaben gehen auf den Beamer. Nur deine eigenen Dateien; die Technik kann jederzeit übernehmen.",
        "fr": "Tes gestes vont au projecteur. Seulement tes propres fichiers ; la régie peut reprendre la main à tout moment.",
        "ro": "Atingerile tale ajung la proiector. Doar fișierele tale; regia poate prelua oricând.",
    },
    "Practice: taps don't reach the projector.": {
        "de": "Übung: Eingaben erreichen den Beamer nicht.",
        "fr": "Entraînement : tes gestes n'atteignent pas le projecteur.",
        "ro": "Exercițiu: atingerile nu ajung la proiector.",
    },
    "You can try everything here.": {"de": "Hier kannst du alles ausprobieren.", "fr": "Tu peux tout essayer ici.", "ro": "Poți încerca totul aici."},
    "Screen shows the banner": {"de": "Der Bildschirm zeigt das Banner", "fr": "L'écran affiche la bannière", "ro": "Ecranul arată bannerul"},
    "Sending to the screen…": {"de": "Wird auf den Bildschirm gesendet…", "fr": "Envoi à l'écran…", "ro": "Se trimite pe ecran…"},
    "Practice:": {"de": "Übung:", "fr": "Entraînement :", "ro": "Exercițiu:"},
    "Your audio is playing": {"de": "Dein Audio läuft", "fr": "Ton audio est en lecture", "ro": "Se redă audio-ul tău"},
    "Your video is on screen": {"de": "Dein Video ist auf dem Bildschirm", "fr": "Ta vidéo est à l'écran", "ro": "Videoclipul tău e pe ecran"},
    "Your picture is on screen": {"de": "Dein Bild ist auf dem Bildschirm", "fr": "Ta photo est à l'écran", "ro": "Poza ta e pe ecran"},
    "Something else is on screen": {"de": "Etwas anderes ist auf dem Bildschirm", "fr": "Autre chose est à l'écran", "ro": "Altceva e pe ecran"},
    "Your set is empty. Add files on your page first.": {
        "de": "Deine Auswahl ist leer. Füge zuerst auf deiner Seite Dateien hinzu.",
        "fr": "Ta sélection est vide. Ajoute d'abord des fichiers sur ta page.",
        "ro": "Setul tău e gol. Adaugă mai întâi fișiere pe pagina ta.",
    },
    "Video": {"de": "Video", "fr": "Vidéo", "ro": "Video"},
    "Audio": {"de": "Audio", "fr": "Audio", "ro": "Audio"},
    "Photo": {"de": "Foto", "fr": "Photo", "ro": "Poză"},
    "From start": {"de": "Von vorn", "fr": "Depuis le début", "ro": "De la început"},
    "Play": {"de": "Abspielen", "fr": "Lecture", "ro": "Redă"},
    "Pause": {"de": "Pause", "fr": "Pause", "ro": "Pauză"},
    "Back to the banner": {"de": "Zurück zum Banner", "fr": "Retour à la bannière", "ro": "Înapoi la banner"},
    "No connection.": {"de": "Keine Verbindung.", "fr": "Pas de connexion.", "ro": "Fără conexiune."},
    "You control the screen now.": {"de": "Du steuerst jetzt den Bildschirm.", "fr": "Tu contrôles maintenant l'écran.", "ro": "Acum controlezi ecranul."},
    "The production desk took control back.": {
        "de": "Die Technik hat die Steuerung zurückgenommen.",
        "fr": "La régie a repris le contrôle.",
        "ro": "Regia a preluat înapoi controlul.",
    },
    "{left} left": {"de": "noch {left}", "fr": "encore {left}", "ro": "mai sunt {left}"},
    # ---------- PIN pages ----------
    "Choose a PIN": {"de": "PIN wählen", "fr": "Choisir un code PIN", "ro": "Alege un PIN"},
    "Enter your PIN": {"de": "PIN eingeben", "fr": "Saisir ton code PIN", "ro": "Introdu PIN-ul"},
    "Choose a PIN of {min} to {max} digits to protect your link. This phone will remember it; on another phone you'll type it once.": {
        "de": "Wähle eine PIN mit {min} bis {max} Ziffern, um deinen Link zu schützen. Dieses Telefon merkt sie sich; auf einem anderen Telefon gibst du sie einmal ein.",
        "fr": "Choisis un code PIN de {min} à {max} chiffres pour protéger ton lien. Ce téléphone s'en souviendra ; sur un autre, tu le taperas une fois.",
        "ro": "Alege un PIN de {min}–{max} cifre ca să-ți protejezi linkul. Telefonul acesta îl ține minte; pe alt telefon îl scrii o singură dată.",
    },
    "Enter the PIN you received from the production team (or the one you chose). This phone will remember it, so you only do this once.": {
        "de": "Gib die PIN ein, die du vom Technik-Team bekommen hast (oder die du gewählt hast). Dieses Telefon merkt sie sich, du musst das nur einmal machen.",
        "fr": "Saisis le code PIN reçu de l'équipe technique (ou celui que tu as choisi). Ce téléphone s'en souviendra, tu ne le fais qu'une fois.",
        "ro": "Introdu PIN-ul primit de la echipa tehnică (sau pe cel ales de tine). Telefonul acesta îl ține minte, deci faci asta o singură dată.",
    },
    "New PIN": {"de": "Neue PIN", "fr": "Nouveau code PIN", "ro": "PIN nou"},
    "PIN": {"de": "PIN", "fr": "Code PIN", "ro": "PIN"},
    "Same PIN again": {"de": "Dieselbe PIN noch einmal", "fr": "Le même code PIN encore", "ro": "Același PIN încă o dată"},
    "Save PIN and open my set": {"de": "PIN speichern und Auswahl öffnen", "fr": "Enregistrer le code PIN et ouvrir ma sélection", "ro": "Salvează PIN-ul și deschide setul"},
    "Open my set": {"de": "Meine Auswahl öffnen", "fr": "Ouvrir ma sélection", "ro": "Deschide setul meu"},
    "Keep it to yourself. If you forget it, the production team can reset it.": {
        "de": "Behalte sie für dich. Wenn du sie vergisst, kann das Technik-Team sie zurücksetzen.",
        "fr": "Garde-le pour toi. Si tu l'oublies, l'équipe technique peut le réinitialiser.",
        "ro": "Păstrează-l pentru tine. Dacă îl uiți, echipa tehnică îl poate reseta.",
    },
    "No PIN, or it doesn't work? Ask the person who sent you this link.": {
        "de": "Keine PIN, oder sie funktioniert nicht? Frag die Person, die dir diesen Link geschickt hat.",
        "fr": "Pas de code PIN, ou il ne marche pas ? Demande à la personne qui t'a envoyé ce lien.",
        "ro": "Nu ai PIN sau nu merge? Întreabă persoana care ți-a trimis linkul.",
    },
    "PIN changed": {"de": "PIN geändert", "fr": "Code PIN modifié", "ro": "PIN schimbat"},
    "Use your new PIN on any other phone. This one stays signed in.": {
        "de": "Nutze deine neue PIN auf jedem anderen Telefon. Dieses bleibt angemeldet.",
        "fr": "Utilise ton nouveau code PIN sur tout autre téléphone. Celui-ci reste connecté.",
        "ro": "Folosește noul PIN pe orice alt telefon. Acesta rămâne conectat.",
    },
    "Back to my set": {"de": "Zurück zu meiner Auswahl", "fr": "Retour à ma sélection", "ro": "Înapoi la setul meu"},
    "Choose {min} to {max} digits. After this, only you know it; the production team can still reset it if you forget.": {
        "de": "Wähle {min} bis {max} Ziffern. Danach kennst nur du sie; das Technik-Team kann sie zurücksetzen, falls du sie vergisst.",
        "fr": "Choisis {min} à {max} chiffres. Ensuite, toi seul le connais ; l'équipe technique peut le réinitialiser si tu l'oublies.",
        "ro": "Alege {min}–{max} cifre. După asta doar tu îl știi; echipa tehnică îl poate reseta dacă îl uiți.",
    },
    "Current PIN": {"de": "Aktuelle PIN", "fr": "Code PIN actuel", "ro": "PIN-ul actual"},
    "New PIN again": {"de": "Neue PIN noch einmal", "fr": "Nouveau code PIN encore", "ro": "PIN-ul nou încă o dată"},
    "Save new PIN": {"de": "Neue PIN speichern", "fr": "Enregistrer le nouveau code PIN", "ro": "Salvează PIN-ul nou"},
    "Cancel": {"de": "Abbrechen", "fr": "Annuler", "ro": "Anulează"},
    "Your current PIN isn't right.": {"de": "Deine aktuelle PIN stimmt nicht.", "fr": "Ton code PIN actuel n'est pas bon.", "ro": "PIN-ul actual nu e corect."},
    "Too many wrong PINs. Try again in {minutes} minutes, or ask the production team.": {
        "de": "Zu viele falsche PINs. Versuch es in {minutes} Minuten wieder oder frag das Technik-Team.",
        "fr": "Trop de codes PIN erronés. Réessaie dans {minutes} minutes, ou demande à l'équipe technique.",
        "ro": "Prea multe PIN-uri greșite. Încearcă din nou în {minutes} minute sau întreabă echipa tehnică.",
    },
    "Too many wrong PINs. The link is locked for {minutes} minutes.": {
        "de": "Zu viele falsche PINs. Der Link ist für {minutes} Minuten gesperrt.",
        "fr": "Trop de codes PIN erronés. Le lien est bloqué pendant {minutes} minutes.",
        "ro": "Prea multe PIN-uri greșite. Linkul e blocat pentru {minutes} minute.",
    },
    "That PIN isn't right. {left} tries left.": {
        "de": "Diese PIN stimmt nicht. Noch {left} Versuche.",
        "fr": "Ce code PIN n'est pas bon. Encore {left} essais.",
        "ro": "PIN-ul nu e corect. Mai ai {left} încercări.",
    },
    "That PIN isn't right. 1 try left.": {
        "de": "Diese PIN stimmt nicht. Noch 1 Versuch.",
        "fr": "Ce code PIN n'est pas bon. Encore 1 essai.",
        "ro": "PIN-ul nu e corect. Mai ai o încercare.",
    },
    "Too many wrong PINs. Try again in 1 minute, or ask the production team.": {
        "de": "Zu viele falsche PINs. Versuch es in 1 Minute wieder oder frag das Technik-Team.",
        "fr": "Trop de codes PIN erronés. Réessaie dans 1 minute, ou demande à l'équipe technique.",
        "ro": "Prea multe PIN-uri greșite. Încearcă din nou peste un minut sau întreabă echipa tehnică.",
    },
    "Choose {min} to {max} digits.": {"de": "Wähle {min} bis {max} Ziffern.", "fr": "Choisis {min} à {max} chiffres.", "ro": "Alege {min}–{max} cifre."},
    "That PIN is too easy to guess. Try another.": {
        "de": "Diese PIN ist zu leicht zu erraten. Nimm eine andere.",
        "fr": "Ce code PIN est trop facile à deviner. Essaie un autre.",
        "ro": "PIN-ul e prea ușor de ghicit. Încearcă altul.",
    },
    "The two PINs aren't the same.": {"de": "Die beiden PINs sind nicht gleich.", "fr": "Les deux codes PIN ne sont pas identiques.", "ro": "Cele două PIN-uri nu sunt la fel."},
    # ---------- messages from the server ----------
    "The vMix PC isn't connected right now.": {
        "de": "Der vMix-PC ist gerade nicht verbunden.",
        "fr": "Le PC vMix n'est pas connecté en ce moment.",
        "ro": "PC-ul vMix nu e conectat acum.",
    },
    "The tablets are on another event right now.": {
        "de": "Die Tablets sind gerade bei einer anderen Veranstaltung.",
        "fr": "Les tablettes sont sur un autre événement en ce moment.",
        "ro": "Tabletele sunt acum pe alt eveniment.",
    },
    "Ask for access first: the production desk hasn't given you control.": {
        "de": "Frag zuerst nach Zugriff: die Technik hat dir die Steuerung noch nicht gegeben.",
        "fr": "Demande d'abord l'accès : la régie ne t'a pas encore donné le contrôle.",
        "ro": "Cere mai întâi acces: regia nu ți-a dat încă controlul.",
    },
    "That file isn't in your set.": {"de": "Diese Datei ist nicht in deiner Auswahl.", "fr": "Ce fichier n'est pas dans ta sélection.", "ro": "Fișierul nu e în setul tău."},
    "That clip isn't in your set.": {"de": "Dieser Ausschnitt ist nicht in deiner Auswahl.", "fr": "Cet extrait n'est pas dans ta sélection.", "ro": "Fragmentul nu e în setul tău."},
    "The mark out has to be at least a second after the mark in.": {
        "de": "Die Endmarke muss mindestens eine Sekunde nach der Startmarke liegen.",
        "fr": "La fin doit être au moins une seconde après le début.",
        "ro": "Sfârșitul trebuie să fie la cel puțin o secundă după început.",
    },
    "Only videos and audio can have a mark in / mark out.": {
        "de": "Nur Videos und Audio können Start- und Endmarken haben.",
        "fr": "Seuls les vidéos et les audios peuvent avoir un début et une fin.",
        "ro": "Doar videoclipurile și audio pot avea început și sfârșit.",
    },
    "Shared by {name}": {"de": "Geteilt von {name}", "fr": "Partagé par {name}", "ro": "Partajat de {name}"},
    "From the library": {"de": "Aus der Bibliothek", "fr": "De la bibliothèque", "ro": "Din bibliotecă"},
    "This page needs JavaScript.": {"de": "Diese Seite braucht JavaScript.", "fr": "Cette page a besoin de JavaScript.", "ro": "Pagina are nevoie de JavaScript."},
    "That file doesn't exist any more.": {"de": "Diese Datei gibt es nicht mehr.", "fr": "Ce fichier n'existe plus.", "ro": "Fișierul nu mai există."},
    "That entry isn't in the set any more.": {"de": "Dieser Eintrag ist nicht mehr in der Auswahl.", "fr": "Cette entrée n'est plus dans la sélection.", "ro": "Intrarea nu mai e în set."},
    "The mark in is too close to the end of the video.": {
        "de": "Die Startmarke liegt zu nah am Ende des Videos.",
        "fr": "Le début est trop près de la fin de la vidéo.",
        "ro": "Începutul e prea aproape de finalul videoclipului.",
    },
    # ---------- accounts (email + password, /me/) ----------
    "My account": {"de": "Mein Konto", "fr": "Mon compte", "ro": "Contul meu"},
    "Create an account": {"de": "Konto erstellen", "fr": "Créer un compte", "ro": "Creează un cont"},
    "Account saved": {"de": "Konto gespeichert", "fr": "Compte enregistré", "ro": "Cont salvat"},
    "On any phone or computer, open {url} and sign in with {email} and your password. Your link keeps working too.": {
        "de": "Öffne auf jedem Telefon oder Computer {url} und melde dich mit {email} und deinem Passwort an. Dein Link funktioniert weiterhin.",
        "fr": "Sur n'importe quel téléphone ou ordinateur, ouvre {url} et connecte-toi avec {email} et ton mot de passe. Ton lien fonctionne toujours.",
        "ro": "Pe orice telefon sau calculator, deschide {url} și conectează-te cu {email} și parola ta. Linkul tău merge în continuare.",
    },
    "With an account you can sign in on any phone or computer at {url}, without your link. Your files, sets and link stay the same, in every organization you take part in.": {
        "de": "Mit einem Konto meldest du dich auf jedem Telefon oder Computer unter {url} an, ohne deinen Link. Deine Dateien, Auswahlen und dein Link bleiben gleich, in jeder Organisation, bei der du mitmachst.",
        "fr": "Avec un compte, tu te connectes sur n'importe quel téléphone ou ordinateur à {url}, sans ton lien. Tes fichiers, sélections et ton lien restent les mêmes, dans chaque organisation où tu participes.",
        "ro": "Cu un cont te conectezi pe orice telefon sau calculator la {url}, fără link. Fișierele, seturile și linkul tău rămân aceleași, în fiecare organizație la care participi.",
    },
    "Email": {"de": "E-Mail", "fr": "E-mail", "ro": "E-mail"},
    "Password": {"de": "Passwort", "fr": "Mot de passe", "ro": "Parolă"},
    "Current password": {"de": "Aktuelles Passwort", "fr": "Mot de passe actuel", "ro": "Parola actuală"},
    "New password": {"de": "Neues Passwort", "fr": "Nouveau mot de passe", "ro": "Parolă nouă"},
    "New password again": {"de": "Neues Passwort noch einmal", "fr": "Nouveau mot de passe encore", "ro": "Parola nouă încă o dată"},
    "Leave the new password empty to keep your current one.": {
        "de": "Lass das neue Passwort leer, um dein aktuelles zu behalten.",
        "fr": "Laisse le nouveau mot de passe vide pour garder l'actuel.",
        "ro": "Lasă parola nouă goală ca să o păstrezi pe cea actuală.",
    },
    "Save": {"de": "Speichern", "fr": "Enregistrer", "ro": "Salvează"},
    "Sign in": {"de": "Anmelden", "fr": "Se connecter", "ro": "Conectare"},
    "Sign in with the email and password of your account to open your set.": {
        "de": "Melde dich mit der E-Mail und dem Passwort deines Kontos an, um deine Auswahl zu öffnen.",
        "fr": "Connecte-toi avec l'e-mail et le mot de passe de ton compte pour ouvrir ta sélection.",
        "ro": "Conectează-te cu e-mailul și parola contului ca să-ți deschizi setul.",
    },
    "No account yet? Open the link you received, then choose Create an account. Forgot your password? Ask the production team to reset it.": {
        "de": "Noch kein Konto? Öffne den Link, den du bekommen hast, und wähle Konto erstellen. Passwort vergessen? Bitte das Technik-Team, es zurückzusetzen.",
        "fr": "Pas encore de compte ? Ouvre le lien reçu, puis choisis Créer un compte. Mot de passe oublié ? Demande à l'équipe technique de le réinitialiser.",
        "ro": "Nu ai încă un cont? Deschide linkul primit și alege Creează un cont. Ți-ai uitat parola? Roagă echipa tehnică să o reseteze.",
    },
    "PIN or password": {"de": "PIN oder Passwort", "fr": "Code PIN ou mot de passe", "ro": "PIN sau parolă"},
    "Enter your PIN or your account password. This phone will remember it, so you only do this once.": {
        "de": "Gib deine PIN oder dein Kontopasswort ein. Dieses Telefon merkt es sich, du machst das nur einmal.",
        "fr": "Saisis ton code PIN ou le mot de passe de ton compte. Ce téléphone s'en souviendra, tu ne le fais qu'une fois.",
        "ro": "Introdu PIN-ul sau parola contului. Telefonul acesta îl ține minte, deci faci asta o singură dată.",
    },
    "That PIN or password isn't right. {left} tries left.": {
        "de": "PIN oder Passwort stimmt nicht. Noch {left} Versuche.",
        "fr": "Le code PIN ou le mot de passe n'est pas bon. Encore {left} essais.",
        "ro": "PIN-ul sau parola nu e corectă. Mai ai {left} încercări.",
    },
    "That email or password isn't right.": {
        "de": "E-Mail oder Passwort stimmt nicht.", "fr": "L'e-mail ou le mot de passe n'est pas bon.", "ro": "E-mailul sau parola nu e corectă.",
    },
    "This account has expired. Ask the production team.": {
        "de": "Dieses Konto ist abgelaufen. Frag das Technik-Team.", "fr": "Ce compte a expiré. Demande à l'équipe technique.", "ro": "Contul a expirat. Întreabă echipa tehnică.",
    },
    "Too many wrong tries. Try again in a few minutes, or ask the production team.": {
        "de": "Zu viele falsche Versuche. Versuch es in ein paar Minuten wieder oder frag das Technik-Team.",
        "fr": "Trop d'essais erronés. Réessaie dans quelques minutes, ou demande à l'équipe technique.",
        "ro": "Prea multe încercări greșite. Încearcă din nou peste câteva minute sau întreabă echipa tehnică.",
    },
    "Enter a valid email address.": {"de": "Gib eine gültige E-Mail-Adresse ein.", "fr": "Saisis une adresse e-mail valide.", "ro": "Introdu o adresă de e-mail validă."},
    "Your current password isn't right.": {"de": "Dein aktuelles Passwort stimmt nicht.", "fr": "Ton mot de passe actuel n'est pas bon.", "ro": "Parola actuală nu e corectă."},
    "That email is already used by another account.": {
        "de": "Diese E-Mail wird schon von einem anderen Konto verwendet.", "fr": "Cet e-mail est déjà utilisé par un autre compte.", "ro": "Acest e-mail e deja folosit de alt cont.",
    },
    "The two passwords aren't the same.": {"de": "Die beiden Passwörter sind nicht gleich.", "fr": "Les deux mots de passe ne sont pas identiques.", "ro": "Cele două parole nu sunt la fel."},
    "Choose a password of at least 8 characters that isn't too common.": {
        "de": "Wähle ein Passwort mit mindestens 8 Zeichen, das nicht zu einfach ist.",
        "fr": "Choisis un mot de passe d'au moins 8 caractères, pas trop courant.",
        "ro": "Alege o parolă de cel puțin 8 caractere, care să nu fie prea comună.",
    },
    # ---------- Telegram for guests, sign-in links, Report ----------
    "Forgot your password?": {"de": "Passwort vergessen?", "fr": "Mot de passe oublié ?", "ro": "Ți-ai uitat parola?"},
    "Check Telegram": {"de": "Schau in Telegram", "fr": "Regarde dans Telegram", "ro": "Verifică Telegram"},
    "If this account has Telegram connected, a sign-in link is on its way. It works once, for 30 minutes.": {"de": "Wenn mit diesem Konto Telegram verbunden ist, ist ein Anmeldelink unterwegs. Er funktioniert einmal, 30 Minuten lang.", "fr": "Si Telegram est connecté à ce compte, un lien de connexion est en route. Il marche une fois, pendant 30 minutes.", "ro": "Dacă acest cont are Telegram conectat, un link de conectare e pe drum. Merge o singură dată, timp de 30 de minute."},
    "No Telegram connected? Ask the production team to reset your password or PIN.": {"de": "Kein Telegram verbunden? Bitte das Technik-Team, dein Passwort oder deine PIN zurückzusetzen.", "fr": "Pas de Telegram connecté ? Demande à l'équipe technique de réinitialiser ton mot de passe ou ton code PIN.", "ro": "Nu ai Telegram conectat? Roagă echipa tehnică să-ți reseteze parola sau PIN-ul."},
    "Back": {"de": "Zurück", "fr": "Retour", "ro": "Înapoi"},
    "This link doesn't work any more": {"de": "Dieser Link funktioniert nicht mehr", "fr": "Ce lien ne marche plus", "ro": "Linkul acesta nu mai merge"},
    "Sign-in links work once, for 30 minutes. Ask for a new one.": {"de": "Anmeldelinks funktionieren einmal, 30 Minuten lang. Fordere einen neuen an.", "fr": "Les liens de connexion marchent une fois, pendant 30 minutes. Demandes-en un nouveau.", "ro": "Linkurile de conectare merg o singură dată, timp de 30 de minute. Cere unul nou."},
    "Send a new link": {"de": "Neuen Link senden", "fr": "Envoyer un nouveau lien", "ro": "Trimite un link nou"},
    "Sign in on this device and choose a new password.": {"de": "Auf diesem Gerät anmelden und ein neues Passwort wählen.", "fr": "Se connecter sur cet appareil et choisir un nouveau mot de passe.", "ro": "Conectează-te pe acest dispozitiv și alege o parolă nouă."},
    "Sign in on this device and open your set.": {"de": "Auf diesem Gerät anmelden und deine Auswahl öffnen.", "fr": "Se connecter sur cet appareil et ouvrir ta sélection.", "ro": "Conectează-te pe acest dispozitiv și deschide-ți setul."},
    "Continue": {"de": "Weiter", "fr": "Continuer", "ro": "Continuă"},
    "Enter your account email. If you connected Telegram, we send you a sign-in link there.": {"de": "Gib die E-Mail deines Kontos ein. Wenn du Telegram verbunden hast, schicken wir dir dort einen Anmeldelink.", "fr": "Saisis l'e-mail de ton compte. Si tu as connecté Telegram, on t'y envoie un lien de connexion.", "ro": "Introdu e-mailul contului. Dacă ai conectat Telegram, îți trimitem acolo un link de conectare."},
    "Send me a sign-in link": {"de": "Anmeldelink schicken", "fr": "M'envoyer un lien de connexion", "ro": "Trimite-mi un link de conectare"},
    "Connected: {name}. If you forget your password or PIN, we send you a sign-in link there, and we tell you when you're added to an event.": {"de": "Verbunden: {name}. Wenn du Passwort oder PIN vergisst, schicken wir dir dort einen Anmeldelink, und wir sagen dir, wenn du zu einem Anlass hinzugefügt wirst.", "fr": "Connecté : {name}. Si tu oublies ton mot de passe ou ton code PIN, on t'y envoie un lien de connexion, et on te prévient quand tu es ajouté à un événement.", "ro": "Conectat: {name}. Dacă îți uiți parola sau PIN-ul, îți trimitem acolo un link de conectare și te anunțăm când ești adăugat la un eveniment."},
    "Disconnect Telegram": {"de": "Telegram trennen", "fr": "Déconnecter Telegram", "ro": "Deconectează Telegram"},
    "Open the bot and press Start. This page notices it by itself.": {"de": "Öffne den Bot und tippe auf Start. Diese Seite merkt es von selbst.", "fr": "Ouvre le bot et appuie sur Démarrer. Cette page le remarque toute seule.", "ro": "Deschide botul și apasă Start. Pagina observă singură."},
    "Open @{bot} in Telegram": {"de": "@{bot} in Telegram öffnen", "fr": "Ouvrir @{bot} dans Telegram", "ro": "Deschide @{bot} în Telegram"},
    "Waiting for Telegram… (the link works for 15 minutes)": {"de": "Warte auf Telegram… (der Link funktioniert 15 Minuten)", "fr": "En attente de Telegram… (le lien marche 15 minutes)", "ro": "Se așteaptă Telegram… (linkul merge 15 minute)"},
    "Optional: connect your Telegram to get a sign-in link if you forget your password or PIN, and a message when you're added to an event.": {"de": "Optional: verbinde dein Telegram, um einen Anmeldelink zu bekommen, wenn du Passwort oder PIN vergisst, und eine Nachricht, wenn du zu einem Anlass hinzugefügt wirst.", "fr": "Facultatif : connecte ton Telegram pour recevoir un lien de connexion si tu oublies ton mot de passe ou ton code PIN, et un message quand tu es ajouté à un événement.", "ro": "Opțional: conectează-ți Telegram ca să primești un link de conectare dacă îți uiți parola sau PIN-ul și un mesaj când ești adăugat la un eveniment."},
    "Connect Telegram": {"de": "Telegram verbinden", "fr": "Connecter Telegram", "ro": "Conectează Telegram"},
    "Report a problem": {"de": "Problem melden", "fr": "Signaler un problème", "ro": "Raportează o problemă"},
    "Forgot your PIN or password? Get a sign-in link on Telegram": {"de": "PIN oder Passwort vergessen? Anmeldelink per Telegram", "fr": "Code PIN ou mot de passe oublié ? Recevoir un lien de connexion sur Telegram", "ro": "Ți-ai uitat PIN-ul sau parola? Primește un link de conectare pe Telegram"},
    "Forgot your PIN? Get a sign-in link on Telegram": {"de": "PIN vergessen? Anmeldelink per Telegram", "fr": "Code PIN oublié ? Recevoir un lien de connexion sur Telegram", "ro": "Ți-ai uitat PIN-ul? Primește un link de conectare pe Telegram"},
    "Thank you": {"de": "Danke", "fr": "Merci", "ro": "Mulțumim"},
    "Your message went to the people who run Vitrine. They'll get back to you if needed.": {"de": "Deine Nachricht ist bei den Verantwortlichen von Vitrine angekommen. Sie melden sich, wenn nötig.", "fr": "Ton message est parti chez les responsables de Vitrine. Ils te recontacteront si besoin.", "ro": "Mesajul tău a ajuns la cei care se ocupă de Vitrine. Te vor contacta dacă e nevoie."},
    "Something wrong, or something to tell the people who run Vitrine? Write it here. They see your name and your event.": {"de": "Etwas stimmt nicht, oder willst du den Verantwortlichen von Vitrine etwas sagen? Schreib es hier. Sie sehen deinen Namen und deinen Anlass.", "fr": "Quelque chose ne va pas, ou un message pour les responsables de Vitrine ? Écris-le ici. Ils voient ton nom et ton événement.", "ro": "Ceva nu merge sau vrei să le spui ceva celor care se ocupă de Vitrine? Scrie aici. Ei îți văd numele și evenimentul."},
    "Your message": {"de": "Deine Nachricht", "fr": "Ton message", "ro": "Mesajul tău"},
    "Send": {"de": "Senden", "fr": "Envoyer", "ro": "Trimite"},
    "Telegram isn't available right now. Try again later.": {"de": "Telegram ist gerade nicht verfügbar. Versuch es später wieder.", "fr": "Telegram n'est pas disponible pour le moment. Réessaie plus tard.", "ro": "Telegram nu e disponibil acum. Încearcă mai târziu."},
    "Write a few words first.": {"de": "Schreib zuerst ein paar Worte.", "fr": "Écris d'abord quelques mots.", "ro": "Scrie mai întâi câteva cuvinte."},
    "You've sent several reports in the last hour. Please wait a little.": {"de": "Du hast in der letzten Stunde mehrere Meldungen geschickt. Bitte warte ein wenig.", "fr": "Tu as envoyé plusieurs signalements dans la dernière heure. Attends un peu.", "ro": "Ai trimis mai multe rapoarte în ultima oră. Te rugăm să aștepți puțin."},
}

DAYS = {
    "de": ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"],
    "fr": ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."],
    "ro": ["lun.", "mar.", "mie.", "joi", "vin.", "sâm.", "dum."],
}
MONTHS = {
    "de": ["Jan.", "Feb.", "März", "Apr.", "Mai", "Juni", "Juli", "Aug.", "Sept.", "Okt.", "Nov.", "Dez."],
    "fr": ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."],
    "ro": ["ian.", "feb.", "mar.", "apr.", "mai", "iun.", "iul.", "aug.", "sept.", "oct.", "nov.", "dec."],
}
WORDS = {
    "from": {"de": "ab", "fr": "à partir du", "ro": "din"},
    "until": {"de": "bis", "fr": "jusqu'au", "ro": "până la"},
    "ongoing": {"de": "laufend", "fr": "en cours", "ro": "în desfășurare"},
}


def t(lang, text, **values):
    out = T.get(text, {}).get(lang, text) if lang and lang != "en" else text
    return out.format(**values) if values else out


# Messages built with numbers (pins.py): the English pattern and the key to translate with.
PATTERNS = [
    (re.compile(r"^Too many wrong PINs\. Try again in (?P<minutes>\d+) minutes?, or ask the production team\.$"),
     "Too many wrong PINs. Try again in {minutes} minutes, or ask the production team."),
    (re.compile(r"^Too many wrong PINs\. The link is locked for (?P<minutes>\d+) minutes\.$"),
     "Too many wrong PINs. The link is locked for {minutes} minutes."),
    (re.compile(r"^That PIN isn't right\. (?P<left>\d+) tr(?:ies|y) left\.$"), "That PIN isn't right. {left} tries left."),
    (re.compile(r"^Choose (?P<min>\d+) to (?P<max>\d+) digits\.$"), "Choose {min} to {max} digits."),
    (re.compile(r"^That PIN or password isn't right\. (?P<left>\d+) tr(?:ies|y) left\.$"), "That PIN or password isn't right. {left} tries left."),
]


def message(lang, text):
    """A finished English message (from pins.py, a model check…) in the guest's language."""
    if not lang or lang == "en" or not text:
        return text
    if text in T:
        return t(lang, text)
    for pattern, key in PATTERNS:
        m = pattern.match(text)
        if m:
            return t(lang, key, **m.groupdict())
    return text


def catalog(lang):
    """The dictionary for the pages' script: {English: translation}."""
    if not lang or lang == "en":
        return {}
    return {en: tr[lang] for en, tr in T.items() if lang in tr}


def from_header(header):
    """The best of our languages from an Accept-Language header ('de-CH,de;q=0.9,en;q=0.8')."""
    best, best_q = "en", -1.0
    for part in (header or "").split(","):
        bits = part.strip().split(";")
        code = bits[0].strip().lower()[:2]
        q = 1.0
        for b in bits[1:]:
            m = re.match(r"\s*q=([0-9.]+)", b)
            if m:
                try:
                    q = float(m.group(1))
                except ValueError:
                    q = 0.0
        if code in CODES and q > best_q:
            best, best_q = code, q
    return best


def language_for(request, person):
    """The person's own choice, else their browser's language (when we have it), else English."""
    if person is not None and getattr(person, "language", "") in CODES:
        return person.language
    return from_header(request.META.get("HTTP_ACCEPT_LANGUAGE", "")) if request is not None else "en"


def _date(d, lang, year, weekday=False):
    if lang not in MONTHS:
        text = f"{d.day} {d:%b}" + (f" {d.year}" if year else "")
        return (f"{d:%a} " + text) if weekday else text
    text = f"{d.day} {MONTHS[lang][d.month - 1]}" + (f" {d.year}" if year else "")
    if lang == "de":
        text = f"{d.day}. {MONTHS[lang][d.month - 1]}" + (f" {d.year}" if year else "")
    return (f"{DAYS[lang][d.weekday()]} " + text) if weekday else text


def when(event, lang, short=True):
    """Event dates in the guest's language (like Service.short_when / Service.when)."""
    if lang not in MONTHS:
        return event.short_when if short else event.when
    year = not short
    start, end = event.starts_on, event.ends_on
    if start and end:
        if start == end:
            return _date(start, lang, year, weekday=True)
        return f"{_date(start, lang, year)} – {_date(end, lang, year)}"
    if start:
        return f"{WORDS['from'][lang]} {_date(start, lang, year)}"
    if end:
        return f"{WORDS['until'][lang]} {_date(end, lang, year)}"
    return WORDS["ongoing"][lang]
