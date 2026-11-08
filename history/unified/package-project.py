from pathlib import Path
import json,zipfile,hashlib,shutil,subprocess
R=Path(__file__).parent;t=json.loads((R/'integration-tests.json').read_text())
assert t['browser']['passed'] and not t['dxf']['audit_errors'] and not t['dxf']['audit_fixes']
report=f'''# Финальная интеграция Вилеи

Основной vileya-project.dxf действительно объединяет 2D и 3D: {len(t['dxf']['layouts'])-1} исходных layouts и отдельный layout предложения, {t['mesh']['elements']} групп элементов / {t['mesh']['triangles']} 3DFACE в modelspace. Исходные house-2d.dxf и house-3d.dxf не перезаписаны интегратором.

## Самостоятельно выполнено

- Перечитаны manifest, JSON 3D и готовые DXF, а не только отчёт предыдущего потока. 2D завершился по тайм-ауту без report-2d.md; недостающий отчёт составлен интегратором на основании проверенных файлов.
- Сопоставлено {t['source_inventory']['original_sheets']} исходных листов из каталога вложения с manifest; 95 DWG включают листы и отдельные виды, а не 95 самостоятельных листов.
- По ранее сохранённым SHA-256 перепроверено {t['originals_unchanged']['checked_files']} исходных/связанных файлов; несовпадений {len(t['originals_unchanged']['mismatches'])}.
- Внешние растровые IMAGE в интегрированном DXF заменены редактируемыми векторными цветными полосами, IMAGEDEF и ссылки на них корректно удалены из производной копии. Исходный компонент сохранён с ресурсами рядом. В основном файле XREF/IMAGE/подложек нет.
- DXF после сохранения перечитан: audit {t['dxf']['audit_errors']} ошибок, {t['dxf']['audit_fixes']} исправлений. Сохранены {t['integration_readback']['preserved_viewports']} viewport исходных layouts, их центры, размеры, номера и view-height. Сохранены исходные 2D-блоки.
- Все {t['mesh']['triangles']} 3DFACE основного DXF сопоставлены с координатами, индексами и слоями JSON; максимальное расхождение координат {t['integration_readback']['3d_vertex_max_error_mm']} мм. Проверены {t['integration_readback']['groups_checked']} GROUP. Все координаты finite, индексы в пределах массива.
- В отдельной проверке интегратора семь колонн и средняя опора крыльца присутствуют; по Y четыре опоры террасы и три крыльца. Нижняя исходная плита Z −200…0, межэтажная Z 3000…3200 сохранены; исходные 10 оболочек крыш не заменены ПК.
- Основной DXF реально отрисован после чтения: титул, план первого этажа4, узлы37. Снимки осмотрены: виды и узлы не пропали. У исходного текста заметны чёрные маски MTEXT и особенности подстановки GOST-шрифтов; это не устранено полностью и явно отмечено в README. Тексты/размеры не следует восстанавливать догадкой.

## HTML и настоящий браузер

Один HTML со встроенными JSON и 39 PNG, собственная ортографическая canvas-проекция с пиксельным z-buffer и hit testing; не видеоролик и не набор статичных видов. CDN/localhost/сервера нет. Открыт реальным Chromium через file://, не через HTTP.

Браузерными событиями проверены орбита, изменение изображения, выключение этажа крыши, категории, раздвижка, четыре вида, масштаб/сдвиг 3D и 2D, выбор поверхности и источник в Inspect, переключение листов. Каждый из 38 исходных PNG декодирован браузером; непустота PNG также проверена пиксельной дисперсией. Предложение скрыто по умолчанию и доступно после явного включения статуса.

Добавлены тестовые замечания к элементу и листу, реально скачан JSON; в совершенно новом browser context без localStorage JSON импортирован и сопоставлен с экспортом. Повторный импорт не дублирует записи. Удаления нет.

Ошибок JavaScript: {len(t['browser']['javascript_errors'])}. Сетевых HTTP(S)-запросов при просмотре: {len(t['browser']['network_requests'])}. Скриншоты лежат в integration-screenshots; подробные исходные результаты — integration-tests.json. Тестовые замечания не встроены в проект и не являются указаниями владельца.

## Ограничения результата

Редактирование геометрии выполняется в CAD. HTML редактирует только замечания. Нет BIM/автосинхронизации самостоятельных плоских листов с 3D или DXF с HTML. 3D — ограниченная реконструкция по чертежам; подробный перечень условностей — report-3d.md/README. Высотная регистрация ленты, лестница, типовые высоты отдельных проёмов, нижние отверстия и малые кровли требуют уточнения.

Нижняя плита200/ПГС400/ЭППС100 и Ø12 вместоØ16 — слова владельца, не обследование. Предложение ПК и открытых площадок не внесено в исходную модель. parent-verdict.md прочитан и приложен: веса и реакции других вариантов не являются проверкой выданной CAD-геометрии. Эти тесты проверяют файлы и согласованность геометрии, а не безопасность дома и не разрешают строительство.
'''
(R/'report-integration.md').write_text(report)
shutil.copy2(R.parent/'terrace-option/parent-verdict.md',R/'parent-verdict.md')
files=[R/n for n in ['vileya-project.dxf','vileya-project.html','house-2d.dxf','house-3d.dxf','README.md','report-2d.md','report-3d.md','report-integration.md','parent-verdict.md','manifest-2d.json','model-3d.json','integration-tests.json','integrate-project.py','verify-integration.py','verify-browser.py','viewer-template.html']]
files += [p for p in (R/'previews-2d').glob('*.png')]
files += [p for p in (R/'2d-work/assets').iterdir() if p.suffix.lower() in ('.jpg','.jpeg','.png')]
files += [R/'2d-work/source-files.json',R/'2d-work/dwg-registry.json']
files += [p for p in (R/'integration-screenshots').iterdir() if p.is_file()]
files += [R/'3d-work'/n for n in ['verification.json','independent-verification.json','input-hashes.json']]
assert all(p.is_file() for p in files)
# No DWG/raw conversion trees, logs, virtualenvs or old structural calculations.
assert not any(p.suffix.lower()=='.dwg' for p in files)
package=R/'vileya-project.zip'
with zipfile.ZipFile(package,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for p in files:z.write(p,p.relative_to(R))
with zipfile.ZipFile(package) as z:
 assert z.testzip() is None
 assert {'vileya-project.dxf','vileya-project.html','README.md','integration-tests.json'} <= set(z.namelist())
 assert z.read('integration-tests.json')==(R/'integration-tests.json').read_bytes()
 names=z.namelist()
r=subprocess.run(['unzip','-t',str(package)],capture_output=True,text=True,errors='replace');(R/'archive-unzip-test.txt').write_text(r.stdout+r.stderr);assert r.returncode==0
checks={'zip':str(package),'entries':len(names),'unzip_t_exit_code':r.returncode,'zipfile_testzip':None,'bytes':package.stat().st_size,'sha256':hashlib.sha256(package.read_bytes()).hexdigest(),'deliverables':{p.name:{'bytes':p.stat().st_size,'path':str(p)} for p in [R/'vileya-project.html',R/'vileya-project.dxf',R/'vileya-project.zip',R/'README.md',R/'integration-tests.json']}}
(R/'archive-verification.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2));print(json.dumps(checks,ensure_ascii=False,indent=2));print(r.stdout.splitlines()[-1])
