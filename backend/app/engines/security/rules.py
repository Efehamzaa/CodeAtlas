"""Güvenlik kuralları kataloğu.

Her kural; ciddiyet, kategori, CWE numarası ve hem teknik hem de yeni başlayanlar için
sade bir açıklamayla birlikte tanımlanır. Böylece rapordaki her bulgu kendi başına anlaşılır.
"""

from dataclasses import dataclass, field

SEVERITIES = ("critical", "high", "medium", "low", "info")

CATEGORY_LABELS = {
    "secrets": "Sızdırılmış gizli bilgiler",
    "code": "Güvensiz kod kalıpları",
    "dependencies": "Zafiyetli bağımlılıklar",
    "config": "Yapılandırma ve dosyalar",
}


@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    category: str
    severity: str
    description: str
    beginner: str
    recommendation: str
    cwe: str | None = None
    references: tuple[str, ...] = field(default_factory=tuple)


_OWASP_SECRETS = "https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html"
_SECRET_FIX = (
    "Anahtarı hemen ilgili servisten iptal edip yenisini üretin (silmek yetmez, git geçmişinde kalır). "
    "Yeni değeri koda değil ortam değişkenine koyun: Python'da os.environ['ANAHTAR'], Node.js'te "
    "process.env.ANAHTAR. .env dosyasını .gitignore'a ekleyin ve depoya yalnızca değersiz bir .env.example koyun."
)
_SECRET_BEGINNER = (
    "Bu, bir servise erişim sağlayan gizli bir anahtar. Depo herkese açıksa onu gören herkes "
    "sizin adınıza bu servisi kullanabilir, ücretlendirme yapabilir veya verilerinize ulaşabilir."
)


def _secret(id_: str, title: str, severity: str = "critical") -> Rule:
    return Rule(
        id=id_, title=title, category="secrets", severity=severity,
        description=f"Kaynak kodda açık metin olarak {title.lower()} bulundu.",
        beginner=_SECRET_BEGINNER, recommendation=_SECRET_FIX, cwe="CWE-798", references=(_OWASP_SECRETS,),
    )


RULES: dict[str, Rule] = {r.id: r for r in [
    # --- Gizli bilgiler -------------------------------------------------------
    _secret("SECRET-AWS-ACCESS-KEY", "AWS erişim anahtarı"),
    _secret("SECRET-AWS-SECRET-KEY", "AWS gizli anahtarı"),
    _secret("SECRET-GITHUB-TOKEN", "GitHub erişim token'ı"),
    _secret("SECRET-GITLAB-TOKEN", "GitLab erişim token'ı"),
    _secret("SECRET-OPENAI-KEY", "OpenAI API anahtarı"),
    _secret("SECRET-ANTHROPIC-KEY", "Anthropic API anahtarı"),
    _secret("SECRET-GOOGLE-API-KEY", "Google / Firebase API anahtarı", "high"),
    _secret("SECRET-SLACK-TOKEN", "Slack token'ı"),
    _secret("SECRET-SLACK-WEBHOOK", "Slack webhook adresi", "high"),
    _secret("SECRET-STRIPE-KEY", "Stripe canlı anahtarı"),
    _secret("SECRET-SENDGRID-KEY", "SendGrid API anahtarı"),
    _secret("SECRET-TWILIO-KEY", "Twilio API anahtarı", "high"),
    _secret("SECRET-NPM-TOKEN", "npm yayınlama token'ı"),
    _secret("SECRET-HUGGINGFACE-TOKEN", "Hugging Face token'ı", "high"),
    _secret("SECRET-DISCORD-TOKEN", "Discord bot token'ı", "high"),
    Rule(
        "SECRET-PRIVATE-KEY", "Özel anahtar (private key)", "secrets", "critical",
        "Depoda bir RSA/EC/SSH/PGP özel anahtarı bulundu.",
        "Özel anahtar bir kapının anahtarı gibidir: sunucuya bağlanmak, imza atmak veya şifreli veriyi "
        "çözmek için kullanılır. Ele geçiren kişi sizin yerinize geçebilir.",
        "Anahtarı geçersiz kılıp yeni bir çift üretin, dosyayı depodan ve git geçmişinden kaldırın "
        "(git filter-repo veya BFG). Anahtarları bir gizli bilgi yöneticisinde saklayın.",
        "CWE-321", (_OWASP_SECRETS,),
    ),
    Rule(
        "SECRET-DB-URL", "Parolalı veritabanı bağlantı adresi", "secrets", "critical",
        "Kullanıcı adı ve parola içeren bir veritabanı bağlantı adresi kodda açıkça yazılmış.",
        "Bu adres veritabanınıza doğrudan bağlanmak için gereken her şeyi içeriyor: sunucu, kullanıcı ve parola.",
        "Veritabanı parolasını değiştirin ve bağlantı adresini DATABASE_URL gibi bir ortam değişkeninden okuyun.",
        "CWE-798", (_OWASP_SECRETS,),
    ),
    Rule(
        "SECRET-JWT", "Kodda gömülü JWT", "secrets", "medium",
        "Kaynak kodda imzalı bir JWT (JSON Web Token) bulundu.",
        "JWT bir giriş bileti gibidir. Süresi dolmamışsa onu bulan kişi oturum açmış kullanıcı gibi davranabilir.",
        "Token'ı koddan kaldırın. Testlerde gerekiyorsa çalışma anında üretin veya süresi dolmuş sahte bir token kullanın.",
        "CWE-798", (_OWASP_SECRETS,),
    ),
    Rule(
        "SECRET-GENERIC", "Koda gömülü parola veya anahtar", "secrets", "high",
        "Adı parola/anahtar/token olan bir değişkene sabit bir metin atanmış.",
        "Parolalar ve anahtarlar koda yazıldığında, kodu gören herkes onları da görür. Ayrıca değiştirmek "
        "için kodu yeniden yayınlamak gerekir.",
        _SECRET_FIX, "CWE-798", (_OWASP_SECRETS,),
    ),
    # --- Güvensiz kod (Python) ----------------------------------------------
    Rule(
        "PY-EVAL", "eval / exec kullanımı", "code", "high",
        "eval() veya exec() metni Python kodu olarak çalıştırır.",
        "Bu fonksiyonlar kendisine verilen metni kod olarak çalıştırır. Metin kullanıcıdan geliyorsa, "
        "saldırgan sunucunuzda istediği komutu çalıştırabilir.",
        "Veriyi ayrıştırmak için ast.literal_eval() veya json.loads() kullanın; dinamik davranış için "
        "fonksiyonları bir sözlükte eşleyin.",
        "CWE-95", ("https://owasp.org/www-community/attacks/Code_Injection",),
    ),
    Rule(
        "PY-OS-COMMAND", "Kabuk komutu çalıştırma (os.system / os.popen)", "code", "high",
        "os.system() ve os.popen() komutu işletim sistemi kabuğunda çalıştırır.",
        "Komutun içine kullanıcıdan gelen bir parça girerse, saldırgan ; veya && ekleyerek kendi komutunu çalıştırabilir.",
        "subprocess.run(['program', 'arg1'], shell=False) kullanın: argümanları liste olarak vermek kabuk enjeksiyonunu engeller.",
        "CWE-78", ("https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html",),
    ),
    Rule(
        "PY-SUBPROCESS-SHELL", "subprocess ile shell=True", "code", "high",
        "subprocess çağrısı shell=True ile yapılmış; komut kabuk üzerinden yorumlanır.",
        "shell=True, komut metnini kabuğa verir. Metinde kullanıcı girdisi varsa komut enjeksiyonuna açıktır.",
        "shell=True'yu kaldırın ve komutu liste olarak verin: subprocess.run(['ls', klasor]).",
        "CWE-78", ("https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html",),
    ),
    Rule(
        "PY-SQL-INJECTION", "SQL enjeksiyonu riski", "code", "high",
        "SQL sorgusu metin birleştirme, f-string veya .format() ile oluşturulup çalıştırılıyor.",
        "Sorguya kullanıcı girdisi doğrudan eklenirse, saldırgan ' OR 1=1 -- gibi bir değerle sorguyu "
        "değiştirip tüm veriyi okuyabilir veya silebilir.",
        "Parametreli sorgu kullanın: cursor.execute('SELECT * FROM users WHERE id = %s', (user_id,)) "
        "veya ORM'in filtre fonksiyonlarını kullanın.",
        "CWE-89", ("https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html",),
    ),
    Rule(
        "PY-PICKLE", "Güvensiz serileştirme (pickle / marshal)", "code", "high",
        "pickle/marshal/dill ile veri yükleniyor; bu biçimler yüklenirken kod çalıştırabilir.",
        "pickle dosyası sadece veri değil, çalıştırılacak talimatlar da taşıyabilir. Güvenilmeyen bir "
        "kaynaktan gelen pickle'ı açmak, saldırganın kodunu çalıştırmak demektir.",
        "Dışarıdan gelen veri için JSON gibi yalnızca veri taşıyan biçimler kullanın.",
        "CWE-502", ("https://cheatsheetseries.owasp.org/cheatsheets/Deserialization_Cheat_Sheet.html",),
    ),
    Rule(
        "PY-YAML-LOAD", "Güvensiz YAML yükleme", "code", "medium",
        "yaml.load() güvenli bir Loader belirtilmeden çağrılmış.",
        "Varsayılan YAML yükleyici dosyadaki özel etiketlerle Python nesneleri oluşturup kod çalıştırabilir.",
        "yaml.safe_load() kullanın veya Loader=yaml.SafeLoader verin.",
        "CWE-502", ("https://pyyaml.org/wiki/PyYAMLDocumentation",),
    ),
    Rule(
        "PY-TLS-VERIFY-OFF", "SSL sertifika doğrulaması kapalı", "code", "medium",
        "HTTP isteği verify=False ile yapılıyor; sunucunun kimliği doğrulanmıyor.",
        "Sertifika doğrulaması, konuştuğunuz sunucunun gerçekten o sunucu olduğunu kanıtlar. Kapatılırsa "
        "aradaki biri trafiği okuyup değiştirebilir.",
        "verify=False'u kaldırın. Kurum içi sertifika kullanıyorsanız verify='/yol/ca.pem' ile CA dosyasını gösterin.",
        "CWE-295", ("https://owasp.org/www-community/attacks/Manipulator-in-the-middle_attack",),
    ),
    Rule(
        "PY-DEBUG-ENABLED", "Hata ayıklama modu açık", "config", "medium",
        "DEBUG = True veya app.run(debug=True) bulundu.",
        "Hata ayıklama modu hatalarda kod parçalarını, ayarları ve bazen etkileşimli bir konsolu "
        "ziyaretçilere gösterir. Geliştirirken yararlıdır, yayında tehlikelidir.",
        "Değeri ortam değişkenine bağlayın: DEBUG = os.getenv('DEBUG') == '1' ve üretimde kapalı tutun.",
        "CWE-489", ("https://flask.palletsprojects.com/en/stable/debugging/",),
    ),
    Rule(
        "PY-WEAK-HASH", "Zayıf hash algoritması (MD5 / SHA-1)", "code", "low",
        "hashlib.md5 veya hashlib.sha1 kullanılıyor.",
        "MD5 ve SHA-1 artık kırılabilir kabul ediliyor. Dosya özeti için sorun olmayabilir ama parola veya "
        "imza için kesinlikle kullanılmamalı.",
        "Güvenlik amaçlı kullanımlarda hashlib.sha256 kullanın; parolalar için bcrypt veya argon2 kullanın. "
        "Güvenlik dışı kullanımlarda usedforsecurity=False verin.",
        "CWE-328", ("https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html",),
    ),
    Rule(
        "PY-CORS-WILDCARD", "Tüm sitelere açık CORS", "config", "medium",
        "CORS ayarında allow_origins=['*'] kullanılıyor.",
        "CORS, tarayıcıda hangi sitelerin API'nize istek atabileceğini belirler. '*' her siteye izin verir; "
        "kimlik bilgisiyle birlikte kullanılırsa başka siteler kullanıcı adına istek atabilir.",
        "İzin verilen adresleri açıkça listeleyin: allow_origins=['https://uygulamam.com'].",
        "CWE-942", ("https://developer.mozilla.org/docs/Web/HTTP/CORS",),
    ),
    Rule(
        "PY-JWT-NO-VERIFY", "JWT imzası doğrulanmıyor", "code", "high",
        "jwt.decode() imza doğrulaması kapatılarak çağrılmış.",
        "İmza doğrulanmazsa herkes kendi JWT'sini üretip istediği kullanıcı gibi giriş yapabilir.",
        "verify_signature seçeneğini kaldırın ve decode çağrısına gizli anahtarı ve algorithms=['HS256'] gibi izinli algoritmaları verin.",
        "CWE-347", ("https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html",),
    ),
    Rule(
        "PY-BIND-ALL", "Sunucu tüm ağ arayüzlerini dinliyor", "config", "low",
        "Sunucu host='0.0.0.0' ile başlatılıyor.",
        "0.0.0.0, sunucunun bilgisayardaki tüm ağ bağlantılarından erişilebilir olması demek. Konteyner "
        "içinde normaldir, kişisel bilgisayarda gereksiz yere dışarıya açar.",
        "Yerelde 127.0.0.1 kullanın; 0.0.0.0'ı yalnızca konteyner veya bilinçli dağıtımlarda kullanın.",
        "CWE-1327",
    ),
    Rule(
        "PY-BOLA", "Yetki kontrolü olmayan kimlikli endpoint (olası BOLA/IDOR)", "code", "medium",
        "Endpoint yolu bir kimlik (id) alıyor ancak fonksiyonda kimlik doğrulama bağımlılığı görünmüyor.",
        "Bir kullanıcı adresteki numarayı değiştirerek (ör. /orders/41 yerine /orders/42) başkasının "
        "verisine ulaşabiliyorsa buna BOLA denir. OWASP API listesinde 1 numaralı risktir.",
        "Endpoint'e Depends(get_current_user) gibi bir kimlik doğrulama ekleyin ve kaydın o kullanıcıya ait olduğunu kontrol edin.",
        "CWE-639", ("https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/",),
    ),
    Rule(
        "PY-TEMPFILE", "Güvensiz geçici dosya (mktemp)", "code", "low",
        "tempfile.mktemp() kullanılıyor; dosya adı ile oluşturulması arasında yarış durumu oluşur.",
        "mktemp sadece bir ad üretir; dosyayı siz oluşturana kadar başka bir süreç aynı adı kapabilir.",
        "tempfile.mkstemp() veya tempfile.NamedTemporaryFile() kullanın.",
        "CWE-377",
    ),
    # --- Güvensiz kod (JavaScript / TypeScript) ----------------------------
    Rule(
        "JS-EVAL", "eval / new Function kullanımı", "code", "high",
        "eval() veya new Function() metni JavaScript kodu olarak çalıştırır.",
        "Metin kullanıcıdan geliyorsa saldırgan tarayıcıda veya sunucuda kendi kodunu çalıştırabilir.",
        "Veriyi JSON.parse() ile ayrıştırın; dinamik davranış için fonksiyon haritası kullanın.",
        "CWE-95", ("https://developer.mozilla.org/docs/Web/JavaScript/Reference/Global_Objects/eval#never_use_direct_eval!",),
    ),
    Rule(
        "JS-XSS-HTML", "Doğrudan HTML yazma (olası XSS)", "code", "medium",
        "innerHTML, outerHTML, document.write veya dangerouslySetInnerHTML ile HTML ekleniyor.",
        "Sayfaya eklenen HTML kullanıcıdan geliyorsa, saldırgan oraya <script> koyup diğer kullanıcıların "
        "tarayıcısında kod çalıştırabilir (XSS).",
        "Metin için textContent kullanın. HTML gerçekten gerekiyorsa önce DOMPurify gibi bir kütüphaneyle temizleyin.",
        "CWE-79", ("https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html",),
    ),
    Rule(
        "JS-COMMAND-EXEC", "Kabuk komutu çalıştırma (child_process)", "code", "high",
        "child_process.exec / execSync ile komut kabukta çalıştırılıyor.",
        "Komuta kullanıcı girdisi karışırsa saldırgan sunucuda istediği komutu çalıştırabilir.",
        "execFile() veya spawn() ile komutu ve argümanları ayrı ayrı verin.",
        "CWE-78", ("https://cheatsheetseries.owasp.org/cheatsheets/Nodejs_Security_Cheat_Sheet.html",),
    ),
    Rule(
        "JS-SQL-INJECTION", "SQL enjeksiyonu riski", "code", "high",
        "SQL sorgusu şablon metni (`${...}`) veya birleştirme ile oluşturulup çalıştırılıyor.",
        "Sorguya kullanıcı girdisi doğrudan eklenirse saldırgan sorguyu değiştirip veriyi okuyabilir veya silebilir.",
        "Parametreli sorgu kullanın: db.query('SELECT * FROM users WHERE id = $1', [id]).",
        "CWE-89", ("https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html",),
    ),
    Rule(
        "JS-TLS-VERIFY-OFF", "TLS sertifika doğrulaması kapalı", "code", "medium",
        "rejectUnauthorized: false veya NODE_TLS_REJECT_UNAUTHORIZED=0 bulundu.",
        "Sertifika doğrulaması kapatılırsa aradaki biri trafiği okuyup değiştirebilir.",
        "Bu ayarı kaldırın; kurum içi sertifikalar için ca seçeneğiyle CA dosyasını verin.",
        "CWE-295",
    ),
    Rule(
        "JS-TOKEN-LOCALSTORAGE", "Token'ın localStorage'da saklanması", "code", "low",
        "Erişim token'ı localStorage'a yazılıyor.",
        "localStorage'daki veriyi sayfadaki her JavaScript okuyabilir; bir XSS açığı token'ın çalınmasına yol açar.",
        "Oturum token'larını HttpOnly ve Secure işaretli çerezlerde saklayın.",
        "CWE-922", ("https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html#local-storage",),
    ),
    Rule(
        "JS-CORS-WILDCARD", "Tüm sitelere açık CORS", "config", "medium",
        "CORS ayarında origin: '*' kullanılıyor.",
        "Her siteye API'nize tarayıcı üzerinden istek atma izni verir.",
        "İzin verilen adresleri açıkça listeleyin.",
        "CWE-942", ("https://developer.mozilla.org/docs/Web/HTTP/CORS",),
    ),
    # --- Yapılandırma ve dosyalar -------------------------------------------
    Rule(
        "FILE-ENV-COMMITTED", "Depoya eklenmiş .env dosyası", "config", "high",
        "Ortam değişkenlerini tutan bir .env dosyası depoya eklenmiş.",
        ".env dosyaları genelde parola ve API anahtarları içerir ve asla depoya girmemelidir.",
        "Dosyayı depodan kaldırın (git rm --cached .env), .gitignore'a ekleyin, içindeki anahtarları yenileyin "
        "ve yerine değersiz bir .env.example koyun.",
        "CWE-538", (_OWASP_SECRETS,),
    ),
    Rule(
        "FILE-KEY-COMMITTED", "Depoya eklenmiş anahtar / sertifika dosyası", "config", "high",
        "Depoda .pem, .key, .p12, .pfx, id_rsa gibi bir anahtar dosyası var.",
        "Bu dosyalar genelde sunucuya erişim veya imzalama için kullanılan gizli anahtarlardır.",
        "Dosyayı depodan ve git geçmişinden kaldırın, anahtarı yenileyin ve .gitignore'a ekleyin.",
        "CWE-321", (_OWASP_SECRETS,),
    ),
    Rule(
        "FILE-CREDENTIALS", "Kimlik bilgisi dosyası", "config", "high",
        "credentials.json, service-account, .npmrc, .pypirc veya .htpasswd gibi kimlik bilgisi dosyası bulundu.",
        "Bu dosyalar bir hizmete giriş yapmak için gereken bilgileri taşır.",
        "Dosyayı depodan kaldırın, içindeki bilgileri yenileyin ve .gitignore'a ekleyin.",
        "CWE-538", (_OWASP_SECRETS,),
    ),
    Rule(
        "FILE-DATABASE", "Depoya eklenmiş veritabanı dosyası", "config", "low",
        "Depoda bir SQLite/veritabanı dosyası var.",
        "Veritabanı dosyası gerçek kullanıcı verisi veya parola hash'leri içerebilir.",
        "Veritabanı dosyalarını .gitignore'a ekleyin; örnek veri gerekiyorsa bir seed script'i kullanın.",
        "CWE-538",
    ),
    Rule(
        "DOCKER-ROOT", "Konteyner root kullanıcısıyla çalışıyor", "config", "low",
        "Dockerfile'da USER komutu yok veya USER root kullanılıyor.",
        "Uygulama konteyner içinde en yetkili kullanıcıyla çalışırsa, bir açık bulunduğunda saldırganın "
        "yapabilecekleri de o kadar artar.",
        "Dockerfile'ın sonunda ayrı bir kullanıcı oluşturup ona geçin: RUN useradd -m app && USER app.",
        "CWE-250", ("https://docs.docker.com/build/building/best-practices/#user",),
    ),
    Rule(
        "DOCKER-LATEST", "Sabitlenmemiş temel imaj (latest)", "config", "info",
        "FROM satırı etiketsiz veya :latest etiketiyle kullanılmış.",
        "latest her gün değişebilir; bugün çalışan imaj yarın farklı (ve belki zafiyetli) bir sürümle derlenebilir.",
        "Belirli bir sürüm kullanın, ör. FROM python:3.12-slim.",
        "CWE-1104",
    ),
    # --- Bağımlılıklar ------------------------------------------------------
    Rule(
        "DEP-VULNERABLE", "Bilinen zafiyeti olan bağımlılık", "dependencies", "high",
        "Kullanılan paket sürümü için OSV veritabanında kayıtlı güvenlik açıkları var.",
        "Projenin kullandığı hazır bir kütüphanenin bu sürümünde herkesin bildiği bir güvenlik açığı var. "
        "Açığın ayrıntıları yayımlandığı için saldırganlar onu kolayca kullanabilir.",
        "Paketi açığın kapatıldığı sürüme yükseltin ve testleri çalıştırın.",
        "CWE-1395", ("https://osv.dev",),
    ),
]}
