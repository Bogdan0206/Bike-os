# Bike OS Connect 1.0.0

Установочные файлы для BikeOS 4.2.0. Открой файл и нажми **Download raw file**. В приватный репозиторий нужно войти через GitHub.

| Платформа | Файл | Установка |
| --- | --- | --- |
| Android | [Скачать ZIP с APK](https://github.com/Bogdan0206/Bike-os/actions/runs/53099798964/artifacts/18385464037) до 15 января 2027 г. | APK с тестовой подписью для личной установки |
| iOS 15.1+ | [BikeOS-Connect-unsigned.ipa](./BikeOS-Connect-unsigned.ipa) | Нужна собственная подпись |
| Linux | [PedalSign-Linux-0.1.zip](./PedalSign-Linux-0.1.zip) | Тестовая утилита для подписи по USB, IPA уже внутри |

[Контрольные суммы SHA-256](./SHA256SUMS) · [Инструкция PedalSign](./PedalSign/README.md) · [Исходники приложения](https://github.com/Bogdan0206/Bike-os/tree/4a4b5dfa258c328aa7efc1e6261a133efdc58c89/Companion)

Для подключения отключи музыку и пульт AtomS3 в меню T-Display. Открой «Приложение», нажми B, подключись к Wi-Fi BIKEOS и введи PIN с экрана в приложении. Доступ в интернет через эту сеть не нужен.

Сборки Android и iOS проверены в GitHub Actions. Установка на реальных телефонах и автоподпись через Apple ID пока не проверены. Для PedalSign используй ZIP с полной структурой файлов.

## Постоянная копия Android

Скачай обе части в одну папку. [Часть 1](./BikeOS-Connect-android.zip.001) · [Часть 2](./BikeOS-Connect-android.zip.002). Открой первую часть в 7-Zip и извлеки APK. Если скачиваешь целую ветку через Code → Download ZIP, сначала распакуй внешний архив.

В PowerShell на Windows можно собрать и распаковать архив без 7-Zip.

```powershell
cmd /c copy /b BikeOS-Connect-android.zip.001+BikeOS-Connect-android.zip.002 Android.zip
Expand-Archive -Path Android.zip -DestinationPath Android
Get-FileHash .\Android\BikeOS-Connect.apk
```

В Linux

```sh
cat BikeOS-Connect-android.zip.001 BikeOS-Connect-android.zip.002 > Android.zip
unzip Android.zip BikeOS-Connect.apk
sha256sum BikeOS-Connect.apk
```

SHA-256 готового APK — `ceaf49154df314d1443c05513a6e0ac9b29f480938d6912ff693ba6053713257`.
