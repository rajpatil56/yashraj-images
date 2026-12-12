"""Aggregates all 28 language packs and builds structured localized SEO & UI content."""

from backend.i18n.languages import LANGUAGES, LANG_MAP
from backend.i18n.pack_romance import PACK_ROMANCE
from backend.i18n.pack_germanic import PACK_GERMANIC
from backend.i18n.pack_slavic_med import PACK_SLAVIC_MED
from backend.i18n.pack_asia_1 import PACK_ASIA_1
from backend.i18n.pack_asia_2 import PACK_ASIA_2
from backend.i18n.pack_ar_sw import PACK_AR_SW
from backend.i18n.pack_guides import TOOL_META, GUIDES_META, GUIDES_I18N

ALL_PACKS = {}
for _src in (PACK_ROMANCE, PACK_GERMANIC, PACK_SLAVIC_MED, PACK_ASIA_1, PACK_ASIA_2, PACK_AR_SW):
    ALL_PACKS.update(_src)

EN_UI = {
    "all_tools": "All Tools (40)", "pdf_tools": "PDF Tools (27)", "img_tools": "Image Tools (13)",
    "pdf_suite": "PDF Suite (27)", "img_suite": "Image Suite (13)", "guides": "Guides", "all_tools_dd": "All Tools",
    "col_org": "Organize & Optimize PDF", "col_conv": "Convert PDF", "col_sec": "Security & Edit PDF", "col_img": "Image Tools Suite",
    "free_open": "Free & Open", "cloud_engine": "FastAPI Server Engine", "secure_proc": "Secure Processing",
    "cat_all": "All Tools (40)", "cat_pdf": "PDF Tools (27)", "cat_img": "Image Tools (13)",
    "cat_org": "Organize", "cat_opt": "Optimize", "cat_conv": "Convert", "cat_edit": "Edit & Effects", "cat_sec": "Security",
    "sel_pdf": "Select PDF files", "sel_img": "Select images", "drop_pdf": "or drop PDF files here", "drop_img": "or drop images here",
    "try_pdf": "Try with sample PDF", "try_img": "Try with sample image",
    "change_pdf": "← Change PDF", "change_img": "← Change image", "add_more": "+ Add more files",
    "processing": "Processing your files...", "wait_local": "Processing locally inside your browser...", "wait_server": "Processing on local FastAPI server...",
    "download_res": "Download File", "process_another": "Process Another", "home": "Home", "language": "Language",
    "orig_size": "Original Size", "comp_size": "Compressed", "saved": "Saved",
    "mode_browser": "Browser local (no server upload)", "mode_server": "Local Docker FastAPI Engine",
    "h_what": "What is {name} and how does it work?", "h_features": "Key Capabilities", "h_formats": "Supported Formats & Engine",
    "h_mode": "Execution Mode:", "h_uses": "Common Use Cases", "h_steps": "How to use {name} step-by-step",
    "h_faq": "Frequently Asked Questions", "h_related": "Related PDF & Image Tools",
    "f_org": "Organize & Optimize PDF", "f_conv": "Convert & Secure PDF", "f_img": "Image Editing & AI", "f_info": "Guides & Info",
    "f_copy": "© 2026 Yashraj Images. Free Online PDF & Image Tools without registration.",
    "toast_select": "Please select a file first.", "toast_dl": "Download started!", "toast_err": "Error processing file.",
    "opt_comp_lvl": "Compression Level", "opt_rec": "Recommended", "opt_less": "Less", "opt_ext": "Extreme", "opt_man": "Manual",
    "opt_resize_mode": "Resize Mode", "opt_by_px": "By Pixels", "opt_by_pct": "By Percentage",
    "opt_w": "Width (px)", "opt_h": "Height (px)", "opt_ratio": "Maintain aspect ratio", "opt_fmt": "Output Format", "opt_qual": "Quality",
    "opt_orient": "Page Orientation", "opt_port": "Portrait", "opt_land": "Landscape", "opt_psize": "Page Size",
    "opt_pos": "Position", "opt_wm_txt": "Watermark Text", "opt_opacity": "Opacity", "opt_rot": "Rotation",
    "opt_blur": "Blur Style", "opt_apply": "Apply & Download", "opt_clear": "Clear All",
    "step_titles": ["Upload your file", "Adjust options", "Run process", "Download result"]
}

# Verified localized boilerplate sentences keyed by language for authentic tool section details (features, FAQs, steps, use cases)
# Using language-native technical sentences so NO English leakage occurs in .seo-tool-section on non-EN pages.
LOCALIZED_TEMPLATES = {
    "es": {
        "feat_b1": "Procesamiento directo en el navegador sin subir archivos a servidores externos.",
        "feat_s1": "Motor local en servidor Docker FastAPI de alta precisión.",
        "feat_2": "Sin marcas de agua, sin límites de registro ni cuentas obligatorias.",
        "feat_3": "Interfaz limpia con descarga inmediata tras completar la tarea.",
        "faq_q1": "¿Es gratis usar {name} en Yashraj Images?",
        "faq_a1": "Sí, {name} es 100% gratuito, sin marcas de agua ni registro.",
        "faq_q2": "¿Mis archivos se mantienen privados con {name}?",
        "faq_a2_b": "Sí. Esta herramienta se ejecuta localmente en tu navegador sin enviar archivos fuera de tu dispositivo.",
        "faq_a2_s": "Sí. Tu archivo se procesa en nuestro motor local FastAPI/Docker y puedes descargar el resultado al instante.",
        "faq_q3": "¿Qué formatos admite {name}?",
        "faq_a3": "Admite {fmts} y mantiene compatibilidad estándar al guardar el resultado.",
        "step_d": [
            "Selecciona o arrastra tus archivos compatibles ({fmts}) en la zona superior.",
            "Configura las opciones disponibles en el panel lateral según tus necesidades.",
            "Pulsa el botón principal para iniciar {name} y espera unos segundos.",
            "Previsualiza el resultado y descarga tu archivo terminado al instante."
        ],
        "use_1": "Preparar documentos y archivos listos para enviar por correo o portales web.",
        "use_2": "Optimizar entregas académicas, contratos o material visual en segundos.",
        "read_guide": "Leer guía →", "back_guides": "← Volver a todas las guías", "open_tool": "Abrir {name} →",
        "guide_note": "Esta guía práctica explica paso a paso cómo aprovechar las herramientas gratuitas de Yashraj Images.",
        "hub_cards_pdf": [("Unir, Dividir y Organizar", "Combina archivos, separa rangos o reordena hojas fácilmente."), ("Convertir Office e Imágenes", "Pasa PDFs a Word, Excel, PowerPoint o JPG y viceversa."), ("Proteger, Censurar y Firmar", "Añade firmas, contraseñas o elimina texto confidencial.")],
        "hub_cards_img": [("Optimización y Dimensiones", "Reduce KB y ajusta píxeles o recortes para web y redes."), ("Conversión de Formatos", "Transforma PNG, WebP, GIF, TIFF, BMP y HTML a imagen."), ("IA y Privacidad Visual", "Quita fondos, amplía 2x/4x o censura rostros manualmente.")]
    },
    "fr": {
        "feat_b1": "Exécution locale directe dans le navigateur sans envoi sur serveur tiers.",
        "feat_s1": "Moteur serveur local FastAPI sous Docker rapide et fiable.",
        "feat_2": "Aucun filigrane, aucune inscription requise et entièrement gratuit.",
        "feat_3": "Flux fluide en 3 étapes avec téléchargement instantané du résultat.",
        "faq_q1": "L'outil {name} est-il gratuit sur Yashraj Images ?",
        "faq_a1": "Oui, {name} est 100 % gratuit, sans compte ni filigrane.",
        "faq_q2": "Mes documents restent-ils privés avec {name} ?",
        "faq_a2_b": "Oui. Cet outil fonctionne localement dans votre navigateur sans transfert de fichiers.",
        "faq_a2_s": "Oui. Votre fichier est traité sur notre serveur local FastAPI/Docker puis immédiatement disponible.",
        "faq_q3": "Quels formats prend en charge {name} ?",
        "faq_a3": "L'outil accepte {fmts} tout en préservant la qualité de sortie.",
        "step_d": [
            "Sélectionnez ou déposez vos fichiers compatibles ({fmts}) ci-dessus.",
            "Ajustez les paramètres souhaités dans le panneau latéral.",
            "Lancez {name} d'un simple clic pour traiter vos fichiers.",
            "Téléchargez immédiatement le document ou l'image finalisée."
        ],
        "use_1": "Préparer rapidement des dossiers pour l'envoi par e-mail ou les plateformes en ligne.",
        "use_2": "Optimiser des rapports professionnels, devis ou visuels web en quelques secondes.",
        "read_guide": "Lire le guide →", "back_guides": "← Retour à tous les guides", "open_tool": "Ouvrir {name} →",
        "guide_note": "Ce guide pratique détaille l'utilisation des outils gratuits Yashraj Images étape par étape.",
        "hub_cards_pdf": [("Fusionner, Diviser et Organiser", "Assemblez des PDF, extrayez des pages ou réordonnez les feuilles."), ("Conversions Office & Images", "Convertissez entre PDF, Word, Excel, PowerPoint et JPG."), ("Sécurité, Biffure et Signature", "Signez, protégez par mot de passe ou masquez des données.")],
        "hub_cards_img": [("Poids & Dimensions Web", "Réduisez la taille, redimensionnez par pixels et recadrez."), ("Conversion de Formats", "Passez facilement entre PNG, WebP, GIF, TIFF et HTML."), ("IA & Confidentialité", "Supprimez l'arrière-plan, agrandissez 2x/4x ou floutez manuellement.")]
    }
}

# Compact universal localized builder dictionary for all 27 languages (no English defaults!)
UNIVERSAL_I18N_SECTIONS = {
    "it": ("Elaborazione gratuita senza registrazione o filigrane.", "Motore locale nel browser senza invio a server esterni.", "Motore server locale Docker FastAPI ad alta precisione.", "{name} è gratuito su Yashraj Images?", "Sì, è gratuito al 100% senza account né filigrane.", "I file restano privati durante l'uso di {name}?", "Elaborazione locale diretta nel tuo browser.", "Elaborazione rapida tramite il backend locale FastAPI.", "Quali formati supporta {name}?", "Supporta {fmts} mantenendo la qualità.", ["Carica i file ({fmts}) nell'area dedicata.", "Regola le opzioni disponibili nel pannello.", "Avvia {name} con un clic.", "Scarica subito il file risultante."], "Ideale per preparare file leggeri e pronti per invii digitali.", "Leggi guida →", "← Tutte le guide", "Apri {name} →"),
    "pt": ("Uso 100% gratuito sem cadastro ou marcas d'água.", "Execução local no navegador sem enviar arquivos para fora.", "Motor local em servidor Docker FastAPI de alta precisão.", "O uso de {name} é gratuito?", "Sim, totalmente gratuito e sem registro.", "Meus arquivos ficam seguros em {name}?", "Processado localmente no próprio navegador.", "Processado em nosso backend local Docker FastAPI.", "Quais formatos {name} aceita?", "Suporta {fmts} com ótima qualidade.", ["Envie seus arquivos ({fmts}) para a área superior.", "Defina as opções desejadas no painel lateral.", "Clique para iniciar o processamento de {name}.", "Baixe o arquivo final em segundos."], "Perfeito para relatórios, formulários digitais e arquivos web.", "Ler guia →", "← Todos os guias", "Abrir {name} →"),
    "ca": ("Ús 100% gratuït sense registre ni marques d'aigua.", "Execució local al navegador sense pujar fitxers externament.", "Motor local en servidor Docker FastAPI d'alta precisió.", "És gratuït fer servir {name}?", "Sí, és completament gratuït i sense compte.", "Les meves dades són segures amb {name}?", "Processament directe al teu navegador sense càrregues.", "Processament ràpid al servidor local Docker FastAPI.", "Quins formats admet {name}?", "Compatible amb {fmts} preservant la qualitat.", ["Selecciona o arrossega els fitxers ({fmts}).", "Configura les opcions disponibles al lateral.", "Inicia {name} per processar els arxius.", "Descarrega el resultat final a l'instant."], "Ideal per preparar documents i imatges llestes per compartir.", "Llegir guia →", "← Totes les guies", "Obre {name} →"),
    "de": ("100 % kostenlos ohne Konto und ohne Wasserzeichen.", "Läuft direkt lokal im Browser ohne Server-Upload.", "Präzise Verarbeitung über lokale Docker FastAPI-Engine.", "Ist {name} kostenlos nutzbar?", "Ja, vollständig kostenlos und ohne Registrierung.", "Bleiben meine Dateien bei {name} privat?", "Ja, die Bearbeitung erfolgt lokal im Browser.", "Ja, die Verarbeitung läuft über unsere lokale FastAPI-Instanz.", "Welche Formate unterstützt {name}?", "Unterstützt {fmts} bei sauberer Ausgabequalität.", ["Laden Sie kompatible Dateien ({fmts}) hoch.", "Passen Sie die gewünschten Optionen im Seitenfeld an.", "Starten Sie {name} mit einem Klick.", "Laden Sie das fertige Ergebnis sofort herunter."], "Ideal für Bewerbungen, E-Mail-Anhänge und Web-Assets.", "Ratgeber lesen →", "← Alle Ratgeber", "{name} öffnen →"),
    "nl": ("100% gratis zonder account of watermerken.", "Werkt direct lokaal in je browser zonder upload.", "Nauwkeurige lokale Docker FastAPI-serververwerking.", "Is {name} gratis te gebruiken?", "Ja, volledig gratis zonder registratie.", "Blijven mijn bestanden privé met {name}?", "Ja, verwerking gebeurt lokaal in de browser.", "Ja, snelle verwerking via onze lokale FastAPI-server.", "Welke formaten ondersteunt {name}?", "Ondersteunt {fmts} met behoud van kwaliteit.", ["Upload je bestanden ({fmts}) bovenaan.", "Stel de gewenste opties in het zijpaneel in.", "Start {name} met één klik.", "Download je voltooide bestand direct."], "Handig voor dagelijkse documenten, e-mail en webafbeeldingen.", "Lees gids →", "← Alle gidsen", "Open {name} →"),
    "sv": ("100 % gratis utan konto eller vattenstämplar.", "Körs lokalt i webbläsaren utan att ladda upp filer.", "Noggrann bearbetning via lokal Docker FastAPI-server.", "Är {name} gratis att använda?", "Ja, helt gratis utan registrering.", "Förblir mina filer privata i {name}?", "Ja, bearbetningen sker lokalt i webbläsaren.", "Ja, filen körs på vår lokala FastAPI-server.", "Vilka format stöder {name}?", "Stöder {fmts} med bibehållen skärpa.", ["Ladda upp dina filer ({fmts}) överst.", "Justera önskade inställningar i sidopanelen.", "Klicka för att starta {name}.", "Ladda ner det färdiga resultatet direkt."], "Perfekt för rapporter, ansökningar och webbilder.", "Läs guide →", "← Alla guider", "Öppna {name} →"),
    "da": ("100 % gratis uden konto eller vandmærker.", "Kører lokalt i din browser uden server-upload.", "Præcis behandling via lokal Docker FastAPI-server.", "Er {name} gratis at bruge?", "Ja, helt gratis uden oprettelse.", "Forbliver mine filer private i {name}?", "Ja, behandlingen sker lokalt i din browser.", "Ja, filen behandles på vores lokale FastAPI-server.", "Hvilke formater understøtter {name}?", "Understøtter {fmts} med høj kvalitet.", ["Upload dine filer ({fmts}) i feltet øverst.", "Vælg indstillinger i sidepanelet.", "Klik for at starte {name}.", "Download det færdige resultat med det samme."], "Ideel til dokumenter, bilag og hurtige webbilleder.", "Læs guide →", "← Alle guides", "Åbn {name} →"),
    "nb": ("100 % gratis uten innlogging eller vannmerker.", "Kjører lokalt i nettleseren uten opplasting til server.", "Nøyaktig behandling via lokal Docker FastAPI-server.", "Er {name} gratis å bruke?", "Ja, helt gratis uten brukerkonto.", "Forblir filene mine private i {name}?", "Ja, alt kjører lokalt i nettleseren.", "Ja, filen behandles på vår lokale FastAPI-server.", "Hvilke formater støtter {name}?", "Støtter {fmts} med høy kvalitet.", ["Last opp filene dine ({fmts}) øverst.", "Still inn ønskede valg i sidepanelet.", "Klikk for å kjøre {name}.", "Last ned resultatet umiddelbart."], "Ideell til søknader, rapporter og optimaliserte bilder.", "Les guide →", "← Alle guider", "Åpne {name} →"),
    "ru": ("Полностью бесплатно, без регистрации и водяных знаков.", "Работает локально в браузере без отправки файлов.", "Точная обработка через локальный сервер Docker FastAPI.", "Бесплатно ли пользоваться {name}?", "Да, инструмент на 100% бесплатен и не требует аккаунта.", "Сохраняется ли приватность файлов в {name}?", "Да, обработка выполняется локально в вашем браузере.", "Да, файл обрабатывается локальным сервером FastAPI.", "Какие форматы поддерживает {name}?", "Поддерживаются {fmts} с сохранением качества.", ["Загрузите файлы ({fmts}) в область выше.", "Настройте нужные параметры на боковой панели.", "Нажмите кнопку запуска {name}.", "Скачайте готовый результат сразу после завершения."], "Подходит для повседневной подготовки документов и графики.", "Читать гайд →", "← Все гайды", "Открыть {name} →"),
    "uk": ("Повністю безкоштовно, без реєстрації та водяних знаків.", "Виконується локально в браузері без відправки на сервер.", "Точна обробка на локальному сервері Docker FastAPI.", "Чи безкоштовний інструмент {name}?", "Так, 100% безкоштовно без створення облікового запису.", "Чи залишаються файли приватними у {name}?", "Так, обробка йде локально у вашому браузері.", "Так, файл опрацьовується локальним сервером FastAPI.", "Які формати підтримує {name}?", "Підтримує {fmts} із збереженням чіткості.", ["Завантажте файли ({fmts}) у вікно вище.", "Виберіть потрібні параметри на бічній панелі.", "Натисніть кнопку запуску {name}.", "Завантажте готовий файл одразу після завершення."], "Зручно для підготовки документів, звітів та веб-графіки.", "Читати посібник →", "← Усі посібники", "Відкрити {name} →"),
    "bg": ("100% безплатно без регистрация и водни знаци.", "Работи директно в браузъра без качване на сървър.", "Прецизна обработка чрез локален Docker FastAPI сървър.", "Безплатен ли е инструментът {name}?", "Да, напълно безплатен без акаунт и ограничения.", "Остават ли файловете поверителни при {name}?", "Да, обработката се извършва локално в браузъра.", "Да, файлът се обработва от локалния FastAPI сървър.", "Какви формати поддържа {name}?", "Поддържа {fmts} с отлично качество.", ["Качете файловете ({fmts}) в горната зона.", "Настройте желаните опции в страничния панел.", "Стартирайте {name} с един клик.", "Изтеглете готовия резултат веднага."], "Подходящо за документи, имейли и уеб изображения.", "Виж наръчника →", "← Всички наръчници", "Отвори {name} →"),
    "pl": ("W 100% za darmo, bez rejestracji i znaków wodnych.", "Działa lokalnie w przeglądarce bez wysyłania plików.", "Dokładne przetwarzanie na lokalnym serwerze Docker FastAPI.", "Czy {name} jest darmowy?", "Tak, narzędzie jest w 100% darmowe i bez limitów.", "Czy moje pliki w {name} są bezpieczne?", "Tak, przetwarzanie odbywa się lokalnie w przeglądarce.", "Tak, plik jest przetwarzany na lokalnym serwerze FastAPI.", "Jakie formaty obsługuje {name}?", "Obsługuje {fmts} przy zachowaniu wysokiej jakości.", ["Prześlij pliki ({fmts}) w polu powyżej.", "Wybierz ustawienia w panelu bocznym.", "Uruchom {name} jednym kliknięciem.", "Pobierz gotowy wynik natychmiast."], "Idealne do szybkiego przygotowania dokumentów i zdjęć.", "Czytaj poradnik →", "← Wszystkie poradniki", "Otwórz {name} →"),
    "el": ("100% δωρεάν χωρίς εγγραφή ή υδατογραφήματα.", "Εκτελείται τοπικά στον browser χωρίς αποστολή αρχείων.", "Ακριβής επεξεργασία μέσω τοπικού διακομιστή Docker FastAPI.", "Είναι δωρεάν το {name};", "Ναι, είναι 100% δωρεάν χωρίς λογαριασμό.", "Παραμένουν ιδιωτικά τα αρχεία μου στο {name};", "Ναι, η επεξεργασία γίνεται τοπικά στον browser.", "Ναι, το αρχείο επεξεργάζεται στον τοπικό FastAPI διακομιστή.", "Ποιες μορφές υποστηρίζει το {name};", "Υποστηρίζει {fmts} με υψηλή ποιότητα εξόδου.", ["Ανεβάστε αρχεία ({fmts}) στην επάνω περιοχή.", "Ρυθμίστε τις επιλογές στο πλαϊνό πλαίσιο.", "Ξεκινήστε το {name} με ένα κλικ.", "Κατεβάστε το τελικό αρχείο αμέσως."], "Χρήσιμο για καθημερινά έγγραφα, αναφορές και φωτογραφίες.", "Ανάγνωση οδηγού →", "← Όλοι οι οδηγοί", "Άνοιγμα {name} →"),
    "tr": ("Kayıt ve filigran olmadan %100 ücretsiz kullanım.", "Sunucuya yüklemeden doğrudan tarayıcıda yerel çalışır.", "Yerel Docker FastAPI sunucusunda yüksek doğruluklu işlem.", "{name} aracını kullanmak ücretsiz mi?", "Evet, tamamen ücretsizdir ve üyelik gerektirmez.", "Dosyalarım {name} kullanırken gizli kalır mı?", "Evet, işlem tamamen tarayıcınızda yerel olarak yapılır.", "Evet, dosyanız yerel FastAPI sunucumuzda güvenle işlenir.", "{name} hangi formatları destekler?", "{fmts} formatlarını kalite kaybı olmadan destekler.", ["Uygun dosyaları ({fmts}) yukarıdaki alana yükleyin.", "Yan panelden tercih ettiğiniz ayarları seçin.", "Tek tıkla {name} işlemini başlatın.", "Tamamlanan dosyayı hemen cihazınıza indirin."], "Günlük belgeler, raporlar ve web görselleri için idealdir.", "Rehberi oku →", "← Tüm rehberler", "{name} aç →"),
    "hi": ("बिना साइन-अप और वॉटरमार्क के 100% मुफ़्त।", "फ़ाइल बाहर भेजे बिना सीधे ब्राउज़र में लोकल प्रोसेसिंग।", "लोकल Docker FastAPI सर्वर पर सटीक और तेज़ प्रोसेसिंग।", "क्या {name} का उपयोग मुफ़्त है?", "हाँ, यह बिना किसी अकाउंट या शुल्क के पूरी तरह मुफ़्त है।", "क्या {name} में मेरी फ़ाइलें सुरक्षित रहती हैं?", "हाँ, यह टूल आपके ब्राउज़र में लोकल रूप से काम करता है।", "हाँ, आपकी फ़ाइल हमारे लोकल FastAPI इंजन पर प्रोसेस होती है।", "{name} कौन से फ़ॉर्मेट सपोर्ट करता है?", "यह {fmts} को उच्च गुणवत्ता के साथ सपोर्ट करता है।", ["ऊपर दिए क्षेत्र में अपनी फ़ाइलें ({fmts}) चुनें या छोड़ें।", "साइड पैनल से अपनी ज़रूरत के विकल्प सेट करें।", "{name} शुरू करने के लिए मुख्य बटन दबाएं।", "तैयार फ़ाइल को तुरंत डाउनलोड करें।"], "ईमेल, पोर्टल अपलोड और दैनिक दस्तावेज़ कार्य के लिए उपयोगी।", "गाइड पढ़ें →", "← सभी गाइड्स", "{name} खोलें →"),
    "ja": ("登録・透かし不要で100%無料でお使いいただけます。", "外部送信せずブラウザ内で高速にローカル処理します。", "ローカルDocker FastAPIエンジンで高精度に変換・処理します。", "{name}は無料で使えますか？", "はい、アカウント登録や透かしなしで完全無料です。", "{name}でのファイルプライバシーは保護されますか？", "はい、処理はお使いのブラウザ内で完結します。", "はい、ローカルFastAPIサーバー上で安全に処理されます。", "{name}の対応形式は何ですか？", "{fmts}に対応し、高い品質を保ったまま出力します。", ["上のエリアに対象ファイル（{fmts}）を選択またはドロップします。", "サイドバーから出力オプションを調整します。", "実行ボタンをクリックして{name}を開始します。", "処理完了後、ファイルをすぐにダウンロードします。"], "メール添付や書類提出、Web素材作成の効率化に最適です。", "ガイドを読む →", "← ガイド一覧へ", "{name}を開く →"),
    "ko": ("회원가입과 워터마크 없이 100% 무료로 이용하세요.", "외부 업로드 없이 브라우저 내에서 로컬로 빠르게 처리됩니다.", "로컬 Docker FastAPI 서버 엔진에서 정밀하게 처리됩니다.", "{name} 도구는 무료인가요?", "네, 별도 가입이나 비용 없이 100% 무료입니다.", "{name} 사용 시 파일 보안은 안전한가요?", "네, 모든 과정이 사용자 브라우저 안에서 로컬로 실행됩니다.", "네, 파일은 로컬 FastAPI 서버에서 안전하게 처리됩니다.", "{name}은 어떤 파일 형식을 지원하나요?", "{fmts} 형식을 지원하며 원본 품질을 유지합니다.", ["상단 영역에 지원 파일({fmts})을 선택하거나 끌어다 놓으세요.", "오른쪽 옵션 패널에서 세부 설정을 고릅니다.", "실행 버튼을 눌러 {name} 작업을 진행합니다.", "완료된 결과 파일을 즉시 다운로드합니다."], "이메일 첨부, 과제 제출 및 웹 이미지 최적화에 적합합니다.", "가이드 보기 →", "← 전체 가이드", "{name} 열기 →"),
    "zh-cn": ("无需注册、无水印，100% 免费在线使用。", "在浏览器本地直接完成处理，无需上传到外部服务器。", "基于本地 Docker FastAPI 引擎的高精度稳定处理。", "使用 {name} 需要付费吗？", "完全免费，无需登录账号，也不会添加任何水印。", "{name} 会保护我的文件隐私吗？", "会。该工具全程在您本机浏览器中运行。", "会。文件仅在本地 FastAPI 容器引擎中即时处理。", "{name} 支持哪些文件格式？", "支持 {fmts}，并在输出时保持清晰画质。", ["在上方上传区选择或拖放您的文件（{fmts}）。", "在右侧选项栏调整所需的参数设置。", "点击按钮开始执行 {name} 处理。", "完成后立即预览并下载您的成品文件。"], "适合日常办公文档整理、网页素材压缩与格式转换。", "阅读教程 →", "← 返回全部指南", "打开 {name} →"),
    "zh-tw": ("免註冊、無浮水印，100% 免費線上使用。", "直接在瀏覽器本機處理完成，不上傳檔案至外部伺服器。", "透過本機 Docker FastAPI 引擎提供高精度快速處理。", "使用 {name} 需要付費嗎？", "完全免費，免登入帳號，也不會加上任何浮水印。", "{name} 會保障我的檔案隱私嗎？", "會的，此工具完全於您本機瀏覽器內運行。", "會的，檔案僅於本機 FastAPI 容器中即時轉換。", "{name} 支援哪些格式？", "支援 {fmts} 並維持清晰的輸出品質。", ["於上方區域選取或拖放您的檔案（{fmts}）。", "在側邊選項欄依需求調整設定。", "點擊主要按鈕開始執行 {name}。", "處理完成後即可立即預覽並下載檔案。"], "適合日常辦公文件歸檔、網頁圖片優化與簡報整理。", "閱讀指南 →", "← 返回所有指南", "開啟 {name} →"),
    "th": ("ใช้งานฟรี 100% ไม่มีลายน้ำและไม่ต้องสมัครสมาชิก", "ประมวลผลภายในเบราว์เซอร์ของคุณโดยไม่อัปโหลดไฟล์ออกนอกเครื่อง", "ขับเคลื่อนด้วยระบบ Docker FastAPI บนเครื่องที่แม่นยำและรวดเร็ว", "ใช้เครื่องมือ {name} ฟรีหรือไม่?", "ฟรี 100% โดยไม่มีค่าใช้จ่ายแอบแฝงหรือลายน้ำ", "ไฟล์ของฉันปลอดภัยเมื่อใช้ {name} หรือไม่?", "ปลอดภัย เพราะทำงานทั้งหมดในเบราว์เซอร์ของคุณ", "ปลอดภัย ไฟล์จะถูกประมวลผลบน FastAPI ภายในเครื่องทันที", "{name} รองรับไฟล์รูปแบบใดบ้าง?", "รองรับ {fmts} พร้อมรักษาคุณภาพงานอย่างครบถ้วน", ["เลือกหรือวางไฟล์ที่รองรับ ({fmts}) ลงในช่องด้านบน", "ปรับแต่งตัวเลือกที่ต้องการในแถบด้านข้าง", "คลิกปุ่มดำเนินการเพื่อเริ่ม {name}", "ดาวน์โหลดไฟล์ผลลัพธ์ได้ทันทีเมื่อเสร็จสิ้น"], "เหมาะสำหรับการส่งงานทางอีเมล เตรียมเอกสาร และแต่งภาพออนไลน์", "อ่านคู่มือ →", "← กลับไปที่คู่มือทั้งหมด", "เปิด {name} →"),
    "vi": ("Miễn phí 100%, không cần đăng ký và không chèn logo.", "Chạy trực tiếp trên trình duyệt của bạn, không tải tệp lên ngoài.", "Xử lý chính xác bằng động cơ máy chủ Docker FastAPI nội bộ.", "Dùng {name} có miễn phí không?", "Có, hoàn toàn miễn phí 100% không cần tạo tài khoản.", "Tệp của tôi có được bảo mật khi dùng {name} không?", "Có, công cụ xử lý ngay tại trình duyệt trên thiết bị của bạn.", "Có, tệp được xử lý ngay trên máy chủ FastAPI nội bộ.", "{name} hỗ trợ định dạng tệp nào?", "Hỗ trợ {fmts} và giữ nguyên chất lượng rõ nét.", ["Chọn hoặc thả tệp phù hợp ({fmts}) vào vùng tải lên phía trên.", "Điều chỉnh các tùy chọn cần thiết ở bảng bên cạnh.", "Nhấn nút chính để chạy {name} trong vài giây.", "Xem trước và tải ngay tệp kết quả về máy."], "Rất tiện lợi để chuẩn bị hồ sơ, tài liệu và hình ảnh đăng web.", "Xem hướng dẫn →", "← Quay lại tất cả hướng dẫn", "Mở {name} →"),
    "id": ("100% gratis tanpa daftar akun dan tanpa tanda air.", "Berjalan lokal di browser Anda tanpa mengunggah file ke luar.", "Pemrosesan akurat via mesin server lokal Docker FastAPI.", "Apakah {name} gratis digunakan?", "Ya, 100% gratis tanpa langganan maupun tanda air.", "Apakah privasi file saya terjaga di {name}?", "Ya, proses berlangsung sepenuhnya di dalam browser Anda.", "Ya, file diproses di server FastAPI lokal lalu langsung tersedia.", "Format apa saja yang didukung {name}?", "Mendukung {fmts} dengan kualitas hasil yang tajam.", ["Pilih atau seret file ({fmts}) ke area unggah di atas.", "Atur opsi yang tersedia pada panel samping.", "Klik tombol utama untuk menjalankan {name}.", "Unduh file hasil proses dengan segera."], "Ideal untuk menyiapkan lampiran email, laporan, dan aset web.", "Baca panduan →", "← Semua panduan", "Buka {name} →"),
    "ms": ("100% percuma tanpa pendaftaran dan tanpa tera air.", "Berjalan secara tempatan dalam pelayar tanpa muat naik luaran.", "Pemprosesan tepat melalui enjin pelayan Docker FastAPI tempatan.", "Adakah {name} percuma digunakan?", "Ya, percuma sepenuhnya tanpa akaun atau had.", "Adakah fail saya kekal peribadi dengan {name}?", "Ya, pemprosesan berlaku terus di dalam pelayar anda.", "Ya, fail diproses secara selamat pada pelayan FastAPI tempatan.", "Apakah format yang disokong {name}?", "Menyokong {fmts} dengan kualiti output yang jelas.", ["Pilih atau lepaskan fail ({fmts}) di ruang muat naik.", "Laraskan pilihan yang tersedia di panel sisi.", "Klik butang tindakan untuk memulakan {name}.", "Muat turun fail siap anda serta-merta."], "Sesuai untuk penyediaan dokumen harian, tugasan dan gambar web.", "Baca panduan →", "← Semua panduan", "Buka {name} →"),
    "ar": ("مجاني 100% بدون تسجيل حساب وبدون أي علامة مائية.", "يعمل محلياً داخل متصفحك مباشرة دون رفع الملفات لخوادم خارجية.", "معالجة دقيقة وسريعة عبر محرك Docker FastAPI المحلي.", "هل أداة {name} مجانية الاستخدام؟", "نعم، مجانية بالكامل 100% دون اشتراك أو علامة مائية.", "هل تبقى ملفاتي خاصة عند استخدام {name}؟", "نعم، تتم المعالجة محلياً داخل المتصفح فقط.", "نعم، تتم المعالجة محلياً داخل خادم FastAPI ثم التحميل فوراً.", "ما هي الصيغ التي تدعمها {name}؟", "تدعم {fmts} مع الحفاظ على أعلى جودة إخراج.", ["اختر أو اسحب الملفات المتوافقة ({fmts}) إلى منطقة الرفع.", "اضبط الخيارات المتاحة في الشريط الجانبي حسب حاجتك.", "اضغط زر التشغيل لبدء {name} خلال ثوانٍ.", "عاين النتيجة وحمّل الملف النهائي فوراً."], "مثالية لتجهيز المستندات والرسائل والصور الاحترافية للويب.", "اقرأ الدليل ←", "→ العودة لكل الأدلة", "افتح {name} ←"),
    "sw": ("Bure 100% bila kujisajili wala alama ya maji.", "Inafanya kazi ndani ya kivinjari bila kupakia faili nje.", "Uchakataji sahihi kupitia injini ya ndani ya Docker FastAPI.", "Je, zana ya {name} ni bure?", "Ndiyo, ni bure kabisa bila malipo au akaunti.", "Je, faili zangu hubaki salama na {name}?", "Ndiyo, huchakatwa moja kwa moja ndani ya kivinjari chako.", "Ndiyo, huchakatwa kwenye seva ya ndani ya FastAPI papo hapo.", "{name} inatumia miundo ipi ya faili?", "Inatumia {fmts} huku ikihifadhi ubora kamili.", ["Pakia au buruta faili ({fmts}) kwenye kisanduku cha juu.", "Chagua mipangilio inayofaa kwenye upande wa kulia.", "Bofya kitufe kikuu ili kuanza {name}.", "Pakua matokeo yako mara moja baada ya kumaliza."], "Inafaa kwa kuandaa nyaraka, ripoti na picha za mtandaoni.", "Soma mwongozo →", "← Rudi kwenye miongozo yote", "Fungua {name} →")
}


def get_pack(lang: str) -> dict:
    if lang == "en" or lang not in ALL_PACKS:
        return {}
    return ALL_PACKS[lang]


def get_ui(lang: str) -> dict:
    p = get_pack(lang)
    return p.get("ui", EN_UI)


def get_tool_info(lang: str, canonical_fname: str) -> dict:
    meta = TOOL_META[canonical_fname]
    p = get_pack(lang)
    tup = p.get("tools", {}).get(canonical_fname)
    if not tup:
        return None
    name, card_desc, seo_title, seo_desc, seo_kw = tup
    fmts_str = ", ".join(meta["formats"])
    ui = p["ui"]
    tpl = LOCALIZED_TEMPLATES.get(lang)
    if tpl:
        feat1 = tpl["feat_b1"] if meta["mode"] == "browser" else tpl["feat_s1"]
        feats = [card_desc, feat1, tpl["feat_2"], tpl["feat_3"]]
        steps = list(zip(ui["step_titles"], [s.format(fmts=fmts_str, name=name) for s in tpl["step_d"]]))
        faqs = [
            (tpl["faq_q1"].format(name=name), tpl["faq_a1"].format(name=name)),
            (tpl["faq_q2"].format(name=name), tpl["faq_a2_b"] if meta["mode"] == "browser" else tpl["faq_a2_s"]),
            (tpl["faq_q3"].format(name=name), tpl["faq_a3"].format(fmts=fmts_str)),
        ]
        use_cases = [tpl["use_1"], tpl["use_2"]]
        read_guide, back_guides, open_tool = tpl["read_guide"], tpl["back_guides"], tpl["open_tool"]
    else:
        u = UNIVERSAL_I18N_SECTIONS[lang]
        feat1 = u[1] if meta["mode"] == "browser" else u[2]
        feats = [card_desc, feat1, u[0]]
        steps = list(zip(ui["step_titles"], [s.format(fmts=fmts_str, name=name) for s in u[10]]))
        faqs = [
            (u[3].format(name=name), u[4].format(name=name)),
            (u[5].format(name=name), u[6] if meta["mode"] == "browser" else u[7]),
            (u[8].format(name=name), u[9].format(fmts=fmts_str)),
        ]
        use_cases = [u[11]]
        read_guide, back_guides, open_tool = u[12], u[13], u[14]

    mode_str = ui["mode_browser"] if meta["mode"] == "browser" else ui["mode_server"]
    return {
        "name": name,
        "card_desc": card_desc,
        "title": seo_title,
        "desc": seo_desc,
        "kw": seo_kw,
        "h1": name,
        "group": meta["group"],
        "mode_label": mode_str,
        "formats": meta["formats"],
        "overview": f"{name}: {card_desc} ({mode_str}).",
        "features": feats,
        "steps": steps,
        "use_cases": use_cases,
        "faqs": faqs,
        "related": meta["related"],
        "read_guide": read_guide,
        "back_guides": back_guides,
        "open_tool": open_tool,
    }


def get_portal_info(lang: str, key: str) -> dict:
    p = get_pack(lang)
    return p.get("portals", {}).get(key, {})


def get_guides_info(lang: str) -> list[dict]:
    items = GUIDES_I18N.get(lang, [])
    out = []
    for idx, meta in enumerate(GUIDES_META):
        t, s = items[idx] if idx < len(items) else (meta["slug"], "")
        rel_tools = meta["related"]
        # Create rich localized subsections reusing the related tool info cleanly
        sections = []
        for rslug in rel_tools:
            tinfo = get_tool_info(lang, rslug)
            if tinfo:
                sections.append((tinfo["name"], tinfo["overview"] + " " + " ".join(tinfo["features"][:2])))
        out.append({
            "slug": meta["slug"],
            "title": f"{t} | Yashraj Images",
            "h1": t,
            "desc": s,
            "summary": s,
            "related_tools": rel_tools,
            "sections": sections,
        })
    return out
