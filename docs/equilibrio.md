# Equilibrio del sistema de rangos

Generado con `python tools/balance.py`. Si cambian las reglas, hay que volver a generarlo.

## Rentabilidad de cada dificultad

Victorias sin desmayos, en rango alto y con la misma duración en solitario y en grupo.

|Dificultad|Minutos|Grupo|Grupo/min|Solitario|Solitario/min|
|---|---:|---:|---:|---:|---:|
|Normal|5|40|8,0|120|24,0|
|Curtido|10|80|8,0|240|24,0|
|Archicurtido|25|250|10,0|750|30,0|

## Misiones y horas para llegar a cada rango

En grupo, ganando siempre y sin desmayos, con misiones de rango alto (de rango maestro en los rangos que lo exigen). Al subir de subrango se pierden los puntos sobrantes, así que cada uno se cuenta por separado.

|Rango|Puntos|Normal|Curtido|Archicurtido|
|---|---:|---:|---:|---:|
|Papel con diarrea|0|0 (0,0 h)|0 (0,0 h)|0 (0,0 h)|
|Bola de lefa|600|15 (1,2 h)|9 (1,5 h)|3 (1,2 h)|
|Nergigante|1500|39 (3,2 h)|21 (3,5 h)|9 (3,8 h)|
|Machalita|2700|69 (5,8 h)|36 (6,0 h)|15 (6,2 h)|
|Bufas de mitsuha|4200|108 (9,0 h)|57 (9,5 h)|21 (8,8 h)|
|La prueba del virgen|6300|162 (13,5 h)|84 (14,0 h)|30 (12,5 h)|
|Fa de rajang|8700|222 (18,5 h)|114 (19,0 h)|42 (17,5 h)|
|El si de fatalis|11700|273 (22,8 h)|141 (23,5 h)|51 (21,2 h)|
|Progresión completa|15600|339 (28,2 h)|174 (29,0 h)|63 (26,2 h)|

## Porcentaje de victorias para no perder puntos

Sin desmayos en las victorias. En la derrota se supone un desmayo en grupo y tres en solitario.

|Dificultad|Grupo|Solitario|
|---|---:|---:|
|Normal|80%|60%|
|Curtido|67%|43%|
|Archicurtido|39%|19%|

## Combinaciones más rentables

Puntos por minuto con las duraciones orientativas. Una misión con varios objetivos o en solitario suele durar más, y eso no está incluido.

|Combinación|Multiplicador|Puntos|Puntos/min|
|---|---:|---:|---:|
|Curtido, rango maestro, solitario, 9 estrellas, varios objetivos|×6,00|480|48,0|
|Archicurtido, rango maestro, solitario, varios objetivos|×4,80|1200|48,0|
|Curtido, rango alto, solitario, 9 estrellas, varios objetivos|×5,50|440|44,0|
|Archicurtido, rango alto, solitario, varios objetivos|×4,30|1075|43,0|
|Normal, rango maestro, solitario, varios objetivos|×4,80|192|38,4|
|Curtido, rango maestro, solitario, varios objetivos|×4,80|384|38,4|
|Curtido, rango maestro, solitario, 9 estrellas|×4,70|376|37,6|
|Archicurtido, rango maestro, solitario|×3,50|875|35,0|

## Simulación de perfiles

**Todo lo de la primera tabla son hipótesis**, no datos reales. Cada perfil se simula 300 veces, con un máximo de 5000 cazas. En una derrota se supone un desmayo en grupo y tres en solitario. No se aplican 9 estrellas ni varios objetivos. En los rangos que lo exigen, todos pasan a misiones de rango maestro.

|Perfil|Rango de misión|Dificultades|Solitario|Victorias|Victorias con desmayo|
|---|---:|---:|---:|---:|---:|
|Principiante|Rango bajo|normal 80%, curtido 20%|0%|65%|40%|
|Experimentado|Rango alto|normal 30%, curtido 60%, archicurtido 10%|0%|85%|20%|
|Experto|Rango maestro|curtido 60%, archicurtido 40%|50%|95%|5%|
|Solo archicurtidos|Rango alto|archicurtido 100%|0%|70%|30%|
|Siempre en solitario|Rango alto|curtido 100%|100%|80%|20%|
|Siempre en grupo|Rango alto|curtido 100%|0%|80%|20%|

|Perfil|Completa los 15.600 puntos|Cazas (mediana)|Tiempo (mediana)|
|---|---:|---:|---:|
|Principiante|0%|-|-|
|Experimentado|100%|372|62,2 h|
|Experto|100%|69|18,2 h|
|Solo archicurtidos|100%|141|58,8 h|
|Siempre en solitario|100%|117|19,5 h|
|Siempre en grupo|100%|563|93,8 h|

