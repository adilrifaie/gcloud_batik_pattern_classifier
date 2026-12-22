# Malaysian Batik Motif Classifier

[Uygulamayı aç](https://batik-classifier-335608673160.us-central1.run.app/) · [API belgeleri](https://batik-classifier-335608673160.us-central1.run.app/docs) · [Servis durumu](https://batik-classifier-335608673160.us-central1.run.app/health)

Uygulama, yüklenen görselin **Malezya** veya **Endonezya** batik üslubundan hangisine daha çok benzediğini tahmin eder. Mevcut MobileNetV2 modeli bu iki sınıfı ayırt eder, tek tek motifleri adlandırmaz.

Bir görsel yükleyin veya örneklerden birini seçin. Sonuç ekranında tahmin, güven yüzdesi, kültür notu ve gecikme değerleri görünür. **Run again** ile aynı görseli tekrar gönderip son 10 isteği karşılaştırabilirsiniz.

## Google Cloud Run

**Proje** My First Project · **Servis** `batik-classifier` · **Bölge** `us-central1`

Cloud Run konsolundaki 30 dakikalık izleme grafikleri aşağıdaki yaklaşık değerleri gösteriyor.

| Ölçüm | Gözlenen değer |
|---|---:|
| Konteyner başlatma süresi | 3,5–4,0 sn |
| Uçtan uca istek gecikmesi (p95), 23.45 civarı | 5,2 sn |
| Uçtan uca istek gecikmesi (p95), 23.55 civarı | 0,1 sn |
| En yüksek aktif konteyner sayısı | 3 |
| En yüksek CPU kullanımı (p95) | %5 |
| En yüksek bellek kullanımı (p95) | %15 |

Saatler UTC+3’tür. p95, ölçümlerin %95’inin aşmadığı değerdir. Grafikler tüm servisi kapsar. Tek bir `/predict` isteğinin soğuk başlangıca denk gelip gelmediği bu verilerden belirlenemez.

## Yerel çalıştırma

FastAPI, web arayüzünü ve API’yi aynı sunucudan sunar. ONNX Runtime modeli başlangıçta bir kez yükler. `model.onnx` ve `model.onnx.data` dosyalarını `model/` klasöründe birlikte tutun.

Python 3.11 veya 3.13 ile proje dizininde çalıştırın.

```bash
python -m venv .venv
```

PowerShell’de `.\.venv\Scripts\Activate.ps1`, Linux veya macOS’ta `source .venv/bin/activate` ile sanal ortamı etkinleştirin.

```bash
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --port 8080
```

[Yerel arayüzü açın](http://127.0.0.1:8080/). Sunucu çalışırken ikinci bir terminalde `python verify.py` komutuyla 20 örnek görseli ve hatalı yüklemeleri sınayabilirsiniz.

## API

`GET /health` servis durumunu ve yüklü sınıfları döndürür. `POST /predict`, `file` alanında tek bir JPEG, PNG veya WebP görseli kabul eder. Sınır 8 MiB ve 16 milyon pikseldir.

```bash
curl -F "file=@test_images/test_batik_03.jpg" http://127.0.0.1:8080/predict
```

Yanıt, tahmin edilen sınıfı, güven yüzdesini, tüm sınıf olasılıklarını, kültür notunu ve model çıkarım süresini içerir. `inference_time_ms` yalnızca ONNX çalıştırma süresini ölçer. Tarayıcı ayrıca isteğin gönderilmesinden JSON yanıtının okunmasına kadar geçen süreyi gösterir.

## Yeniden dağıtım

Google Cloud CLI’da hedef projeyi kontrol edin. Proje kökünde `sh deploy.sh` komutu, Dockerfile kullanarak servisi `us-central1` bölgesine herkese açık olarak dağıtır.
