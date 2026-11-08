# Карта материалов

## Версионируемое
- sources/dwg:136 файлов, включая95DWG. Хеши вsources/inventory.json.
- model/house.json:146 элементов исходной реконструкции.
- model/sheets.json + assets/sheets:38 исходных листов и отдельно превью отклонённого варианта.
- variants/rejected-mixed-pk:179-элементная модель с17ПК, планDXF/PDF, исходная геометрия варианта, явныйstatus=rejected.
- history: прежние расчётные отчёты,JSON/CSV и скрипты, включая ошибки/ограничения. Исторические файлы не считаются текущими указаниями.

## Большие готовые файлы оставлены на месте
Реестрhistory/local-artifacts.json фиксирует точные абсолютные пути, размеры иSHA-256. Основная прежняя папка:
`/Users/user/personal/house-vileya/`

Объединённый исходный проект:
`/Users/user/personal/house-vileya/unified/vileya-project.dxf`

Просмотрщик:
`/Users/user/personal/house-vileya/unified/vileya-project.html`

Отклонённая раскладка сПК:
`/Users/user/personal/house-vileya/unified/pk-option/vileya-project-pk.html`

Это локальные ссылки, не переносимые зависимости новогоHTML-build. При переносе Git-репозитория HTML пересобирается изassets/model/web; полный историческийDXF нужно переносить отдельно или портировать старый конвейер.

## Что воспроизводится сейчас
make test — файлы/геометрия/статусы; make viewer — исходный офлайнHTML; make viewer-rejected — архивныйHTML с явной пометкой; make export-3d — только3D-DXF.

Это не обещание повторить прежние расчёты или автоматически получить полный2D/3D-DXF. Старые генераторы и промежуточные extracted-DXF по-прежнему находятся в прежней рабочей папке.
