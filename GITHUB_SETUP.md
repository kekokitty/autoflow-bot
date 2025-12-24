# GitHub'a Yükleme Adımları

## 1. GitHub'da Yeni Repository Oluştur

1. GitHub'a git: https://github.com/new
2. Repository adı: `autoflow-bot` (veya istediğiniz isim)
3. Public veya Private seçin
4. "Create repository" butonuna tıklayın

## 2. Git İlk Kurulumu (Eğer henüz yapmadıysanız)

```bash
git config --global user.name "Your Name"
git config --global user.email "your.email@example.com"
```

## 3. Projeyi Git Repository'ye Dönüştür

```bash
cd autoflow-bot
git init
git add .
git commit -m "Initial commit: AutoFlow Bot - Multi-platform monitoring system"
```

## 4. GitHub Repository'ye Bağla ve Yükle

```bash
# GitHub'dan aldığınız URL'i kullanın (örnek):
git remote add origin https://github.com/YOUR_USERNAME/autoflow-bot.git
git branch -M main
git push -u origin main
```

## 5. Önemli Notlar

- ✅ `.env` dosyası `.gitignore`'da olduğu için yüklenmeyecek (güvenlik)
- ✅ `.env.example` dosyası yüklenecek (şablon olarak)
- ✅ Database dosyaları (`.db`) yüklenmeyecek
- ✅ Log dosyaları yüklenmeyecek
- ✅ `__pycache__` klasörleri yüklenmeyecek

## 6. Sonraki Adımlar

1. GitHub'da `.env.example` dosyasını kontrol edin
2. README.md'yi güncelleyin (gerekirse)
3. LICENSE dosyası ekleyin (isteğe bağlı)
4. GitHub Actions ile CI/CD ekleyebilirsiniz (isteğe bağlı)

