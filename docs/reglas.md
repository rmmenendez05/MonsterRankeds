# Reglas de puntuación

Los valores están en `src/services/ranking.py`. El análisis de equilibrio, en `docs/equilibrio.md`.

## Fórmula

- **Victoria:** (base + base × suma de bonificaciones) × monstruos − penalización
- **Victoria en rango bajo:** lo mismo, pero con los puntos ganados a la mitad: (base + base × suma de bonificaciones) × 0,5 × monstruos − penalización
- **Derrota:** −penalización
- **Penalización:** 60 × desmayos, más 100 si se pierde, con un máximo de 180 por jugador y partida. No lleva multiplicador ni se multiplica por los monstruos.

| Dificultad | Puntos base |
|---|---:|
| Normal | 40 |
| Curtido | 80 |
| Archicurtido | 250 |

| Condición | Bonificación |
|---|---:|
| Rango alto | ninguna |
| Rango maestro | +0,5 |
| En solitario | +1 |
| Varios objetivos (2 a 4 monstruos; la misma con cualquier número) | +0,3 |

Las bonificaciones no se acumulan unas sobre otras: se suman y se aplican una sola vez sobre la base. Rango maestro en solitario es 0,5 + 1 = 1,5, no 1,5 × 2. Ejemplo: curtido en solitario con 2 monstruos, (80 + 80 × (1 + 0,3)) × 2 = 368.

Lo ganado se multiplica por el número de monstruos de la misión, además de la bonificación de varios objetivos: con 3 monstruos, una curtida de rango alto en grupo da (80 + 80 × 0,3) × 3 = 312.

No hay archicurtidos de rango bajo. Sin más bonificaciones, valen 250 en rango alto y 375 en rango maestro.

## Excepciones

- `/hunt` no pide el monstruo: la dificultad es la que elige el jugador. Para los monstruos especiales (Alatreon, Fatalis, Gogmazios, Kulve Taroth, Safi'jiiva) hay que elegir archicurtido.
- En Rise, los afligidos (rango maestro) y los Apex (rango alto) cuentan como curtidos. Los Risen, Primordial Malzeno y Amatsu, como archicurtidos, así que en Rise solo hay archicurtidos en rango maestro.
- No valen las misiones de evento fáciles de repetir: "Aquí no hay quien viva".

La lista de misiones excluidas está en `src/models/hunt.py`.

## Rangos

Cada rango tiene tres subrangos: bajo, alto y maestro. Hay que completar los tres para pasar al siguiente.

| Rango | Por subrango | Total |
|---|---:|---:|
| Papel con diarrea | 200 | 600 |
| Bola de lefa | 300 | 900 |
| Nergigante | 400 | 1200 |
| Machalita | 500 | 1500 |
| Bufas de Mitsuha | 700 | 2100 |
| La prueba del virgen | 800 | 2400 |
| Fa de Rajang | 1000 | 3000 |
| El sí de Fatalis | 1300 | 3900 |

- Al subir se empieza en 0: los puntos sobrantes se pierden.
- No se saltan rangos ni subrangos: cada caza sube uno como mucho.
- Al perder puntos se puede bajar de subrango o de rango, pero nunca de 0 en el primero.
- En el último subrango posible de cada juego los puntos se siguen acumulando.
- En Fa de Rajang y El sí de Fatalis solo cuentan las misiones de rango maestro, tanto para subir como para bajar. Las demás se guardan con 0 puntos. Para llegar a Fa de Rajang vale cualquier misión.
- El tope de Wilds es La prueba del virgen, rango maestro, porque el juego no tiene misiones de rango maestro hasta su expansión.
- Cada juego tiene su propio rango.

## RC y RM

Cada persona tiene un RC (rango de cazador), común a todos los juegos, que sube con la actividad en el servidor. No depende de los puntos de las cazas y nunca baja.

- Escribir un mensaje suma 1 de actividad, como mucho una vez por minuto.
- Registrar una caza suma 5.
- Cada 20 de actividad se sube un RC. Se empieza en RC 1.
- Cada 10 RC se suma 1 RM: con RC 10, RM 1; con RC 20, RM 2.

Solo cuenta para quien ya tiene cuenta. Los valores están en `src/services/activity.py`.

## Contradicciones del reglamento original

| Punto | Contradicción | Qué se ha aplicado |
|---|---|---|
| Combinación máxima (sección 3 y caso E) | Aplica las 9 estrellas de curtido a un archicurtido y pide 1500. | Resuelta: ya no hay bonificación de 9 estrellas. El máximo es (250 + 250 × (0,5 + 1 + 0,3)) × 4 monstruos = 2800. |
| Rango bajo | Sumaba +0,5, así que daba más puntos que el rango alto. | Resuelta: multiplica el total por 0,5. |
| Saltar rangos | Prohíbe saltar subrangos y a la vez exige conservar los puntos sobrantes. | Resuelta: cada caza sube un subrango como mucho y los sobrantes se borran. |

## Cambios posteriores al reglamento

Las penalizaciones originales (−120 por derrota, y −100, −200 y −300 en misiones en grupo de más de ×3) se sustituyeron por la regla única de arriba. Por eso los casos G, H, I y J esperan −100, −160, −160 y −160.

Se quitó la bonificación de 9 o 10 estrellas (+1,2 en curtidos). `/hunt` tampoco pide ya el tiempo ni cuántas personas erais: solo si fue en solitario (opción `solear`, opcional; vacía es en grupo).

Después se quitaron el monstruo y el arma. `/hunt` pide el rango de la misión (bajo, alto o maestro) y cuántos monstruos tenía (opción `monstruos`, de 1 a 4; vacía es 1). Con 2 o más se aplica la bonificación de varios objetivos. La tarjeta de perfil ya no muestra el arma más usada ni el monstruo más cazado, y el historial muestra la estrella del rango de la misión. De las cazas anteriores se guarda cuántos monstruos eran; las de la versión 1.0 con varios objetivos cuentan como dos.

Las bonificaciones pasaron a sumarse sobre la base: se restó 1 a solitario (+2 → +1) y a varios objetivos (+1,3 → +0,3). En grupo el multiplicador no pasa de ×1,8. Después, lo ganado pasó a multiplicarse también por el número de monstruos; el máximo es (250 + 250 × (0,5 + 1 + 0,3)) × 4 = 2800. Las cazas ya registradas conservan sus puntos.

## Tests

```
python -m unittest
```
