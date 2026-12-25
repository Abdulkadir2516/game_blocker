# Laboratuvar Oyun Sitesi Engelleme Sistemi (PC Kontrol)

Bilgisayar laboratuvarlarında öğrencilerin ders dışı oyun sitelerine girmesini engellemek için geliştirilmiş, **yerel ağ (LAN)** tabanlı, **Django** yönetim panelli ve **Groq (LLM)** destekli iki parçalı kontrol sistemidir.

## Sistem Mimarisi

Proje birbiriyle yerel ağ üzerinden haberleşen iki ana bileşenden oluşur:

1. **Öğretmen Bilgisayarı (Django Sunucu & Web Paneli):**
   * Sistemi tek tıkla **Aktif / Pasif** durumuna getirme.
   * **İzinli (Whitelist)** ve **Yasaklı (Blacklist)** site/anahtar kelime listelerini dinamik olarak yönetme.
   * Öğrenci bilgisayarlarında listede bulunmayıp yapay zekaya sorulan siteleri **Öneri** olarak görme ve tek tıkla yasaklı/izinli listesine ekleme.

2. **Öğrenci Bilgisayarları (Python İstemci):**
   * Arka planda çalışır ve belirli aralıklarla öğretmen bilgisayarından güncel durum ile listeleri çeker.
   * Aktif tarayıcı (Chrome, Edge, Firefox, Opera, Brave) sekme başlıklarını izler.
   * Girilen site **İzinli** listedeyse dokunmaz, **Yasaklı** listedeyse yalnızca o sekmeyi (`Ctrl + W`) kapatır.
   * İki listede de olmayan bir siteyle karşılaşırsa **Groq API** üzerinden oyun sitesi olup olmadığını sorgular, gerekiyorsa sekmeyi kapatır ve bu siteyi öğretmen paneline öneri olarak gönderir.

## Kullanılan Teknolojiler

* **Backend & Panel:** Python, Django, Bootstrap 5, SQLite
* **İstemci:** Python, `pygetwindow`, `pyautogui`, `requests`, `python-dotenv`
* **Yapay Zeka:** Groq API (`llama-3.1-8b-instant`)

## Kurulum ve Çalıştırma

### 1. Öğretmen Bilgisayarı (Sunucu)

```bash
pip install django
python manage.py makemigrations
python manage.py migrate
python manage.py runserver 0.0.0.0:8000