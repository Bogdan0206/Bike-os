# Bike-os
Велокомпьютер и пульт на MicroPython, приложение Bike OS connect на React Native и Expo.

> [!WARNING]
> **BikeOS — проект, целиком созданный в стиле вайбкодинга.** Весь код написан с помощью ИИ. В прошивке и приложении возможны баги.
>
> Совместимость с вашим GPS-модулем не гарантирована. BikeOS может не получать координаты или неверно показывать скорость и расстояние. Перед поездкой сверьте распиновку и скорость UART с настройками прошивки, затем проверьте приём на открытом месте.

| Компонент | Путь | Версия |
|---|---|---|
| LILYGO T-Display S3 | kit/firmware | 5.1.0 |
| M5Stack AtomS3 с экраном | kit/atoms3 | 5.2.0 |
| iOS и Android | Companion | 2.1.0 |
| Подпись IPA на Linux | [PedalSign](PedalSign/README.md) | 0.2.0 |

[Скачать PedalSign c Bike OS Connect](https://github.com/Bogdan0206/Bike-os/releases/tag/pedalsign-v0.2.0) · [Что изменилось](PedalSign/RELEASE.md)

## Первый запуск
В корне проекта выполните `python setup_pair.py`. Скрипт создаёт общий локальный ключ двух плат, повторный запуск оставляет его прежним. Для сохранения существующей пары до запуска скопируйте свой старый motion_key.py в kit/atoms3. С новым ключом обновите обе платы из одной папки.
Не публикуйте ключ, резервные копии или собранный образ с ключом. base.bin — исходный загрузочный образ MicroPython без файлов проекта.

## Проверка и сборка
В корне проекта
```sh
python -m pip install littlefs-python Pillow
python kit/firmware/build.py
python kit/tests/test_motion.py
cd Companion
npm ci
npm test
npx expo export --platform all
```
Для Windows вместо python можно использовать py, если python также доступен для npm test.
Подробности установки в [START_RU.txt](START_RU.txt) и [kit/README_RU.txt](kit/README_RU.txt).
В GitHub Actions используется временный ключ. Прошивка и секреты не публикуются.
Экспорт Expo проверяет сборку JavaScript. Для установки на телефоны нужно собрать и подписать приложения.
Аппаратные тесты на реальных устройствах ещё предстоят.
