# BikeOS

Велокомпьютер на **LILYGO T-Display S3** с GPS, беспроводным пультом **AtomS3** и приложением **Bike OS Connect** для Android и iPhone.

> [!WARNING]
> **BikeOS — проект, целиком созданный в стиле вайбкодинга.** Весь код написан с помощью ИИ. В прошивке и приложении возможны баги.
>
> Совместимость с вашим GPS-модулем не гарантирована. BikeOS может не получать координаты или неверно показывать скорость и расстояние. Перед поездкой сверьте распиновку и скорость UART с настройками прошивки, затем проверьте приём на открытом месте.

[Скачать BikeOS 4.2.0](https://github.com/Bogdan0206/Bike-os/releases/tag/v4.2.0) · [Инструкция по установке](https://github.com/Bogdan0206/Bike-os/blob/v4.2.0/packaging/420/README-RU.txt) · [Архив версий](https://github.com/Bogdan0206/Bike-os/tree/and-version)

## Что скачать

| Устройство | Файл | Что понадобится |
| --- | --- | --- |
| LILYGO T-Display S3 | [BikeOS 4.2.0 · BIN](https://github.com/Bogdan0206/Bike-os/releases/download/v4.2.0/BikeOS-4.2.0-T-Display-S3.bin) | Обычная модель 170×320, 16 МБ Flash, 8 МБ Octal PSRAM |
| M5Stack AtomS3 | [BikeOS Motion · ZIP](https://github.com/Bogdan0206/Bike-os/releases/download/v4.2.0/BikeOS-4.2.0-AtomS3.zip) | Модель C123 с экраном и MicroPython |
| Android | [Bike OS Connect 1.0.0 · APK](https://github.com/Bogdan0206/Bike-os/releases/download/v4.2.0/BikeOS-Connect.apk) | Сборка с тестовой подписью для личной установки |
| iPhone | [Bike OS Connect 1.0.0 · IPA](https://github.com/Bogdan0206/Bike-os/releases/download/v4.2.0/BikeOS-Connect-unsigned.ipa) | iOS 15.1 или новее. Перед установкой подпиши IPA |
| Linux | [PedalSign 0.1 · ZIP](https://github.com/Bogdan0206/Bike-os/releases/download/v4.2.0/PedalSign-Linux-0.1.zip) | Экспериментальная утилита для подписи и установки по USB. IPA уже внутри |

[Контрольные суммы SHA-256](https://github.com/Bogdan0206/Bike-os/releases/download/v4.2.0/SHA256SUMS) · [Настройка PedalSign](https://github.com/Bogdan0206/Bike-os/blob/downloads/PedalSign/README.md)

## Первая установка

> [!WARNING]
> Полный BIN заменяет настройки и поездки. Сначала сделай резервную копию. **Не прошивай AtomS3 образом T-Display.**

Если обе платы уже работают в паре на версии 4.2.0, для подключения телефона достаточно установить Bike OS Connect.

1. **Велокомпьютер.** Отключи внешнее питание и подключи T-Display к компьютеру по USB. Запиши BIN с адреса `0x0` и нажми Reset. [Команды для Windows и Linux](https://github.com/Bogdan0206/Bike-os/blob/v4.2.0/packaging/420/README-RU.txt).
2. **Пульт по желанию.** Распакуй ZIP для AtomS3. Из одной и той же папки запусти `pair.py` сначала для T-Display, затем для AtomS3. Подключай платы по одной и каждый раз проверяй порт. Скрипт создаст на компьютере общий ключ `motion_key.py`. Храни его локально.
3. **Проверка пульта.** На T-Display отключи режим приложения, открой **ATOM S3** и нажми **B**. После подключения попробуй переключить страницу поездки с пульта.

## Подключение телефона

1. На T-Display выключи музыку и пульт AtomS3. Открой **Меню → 8. Приложение** и нажми **B**.
2. На телефоне выбери сеть Wi-Fi **BIKEOS** и введи пароль с дисплея. Оставайся в сети без интернета. Если появится запрос, разреши доступ к локальной сети.
3. В Bike OS Connect сверь IP-адрес с дисплеем (обычно `192.168.4.1`) и введи **шестизначный PIN**. Для проверки открой «Пульт» и переключи экран велокомпьютера. Это работает и без GPS.

При каждом запуске точки доступа пароль и PIN меняются. Чтобы вернуться к пульту AtomS3, выключи точку доступа кнопкой **B** на T-Display. В версии 4.2.0 режим приложения и Bluetooth-пульт работают по очереди.

## Поездка и GPS

На 20 страницах поездки можно смотреть скорость, расстояние, часы, прогресс по целям и направление домой. В приложении доступны таймер, секундомер, настройки и журнал. Поездки в журнал сохраняются вручную.

Для GY-GPS6MV2 подключи **TX модуля к GPIO18**, а **GND к GND**. RX модуля оставь свободным. Питание VCC выбирай по документации своей платы GPS. BikeOS читает NMEA через UART1 на скорости 9600 бод.

На странице **8/20 «Данные GPS»** проверь статус приёмника.

| Статус | Что означает |
| --- | --- |
| `OFF` | В последние 2,5 секунды не поступало корректных сообщений GPS. Проверь питание, общий GND и провод TX |
| `WAIT` | Сообщения поступают, достоверной скорости пока нет. Дай антенне открытый обзор неба |
| `FIX` | Приёмник передал достоверные данные о скорости |

Счётчик показывает спутники, которые приёмник использует для определения позиции. При `WAIT` он может оставаться на нуле.

## Исходники

[Прошивка T-Display](https://github.com/Bogdan0206/Bike-os/tree/v4.2.0/kit/firmware) · [Пульт AtomS3](https://github.com/Bogdan0206/Bike-os/tree/v4.2.0/kit/atoms3) · [Приложение React Native / Expo](https://github.com/Bogdan0206/Bike-os/tree/v4.2.0/Companion) · [Тесты](https://github.com/Bogdan0206/Bike-os/tree/v4.2.0/kit/tests) · [PedalSign](https://github.com/Bogdan0206/Bike-os/tree/downloads/PedalSign)

Сборки Android и iOS прошли проверку в GitHub Actions. Работу приложения на физических телефонах и автоматическое продление подписи через Apple ID ещё предстоит проверить.
