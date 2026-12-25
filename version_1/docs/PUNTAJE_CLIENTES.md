# Puntaje de prioridad de los clientes

Número de **0 a 100** que ordena a los clientes para decidir **a quién llamar primero**. Es una guía de trabajo, no una predicción de venta.

> **Estado:** los valores (25, 20, 30…) son los de la maqueta (`frontend/mockup-clientes/`). **No salen de ventas reales**: están *pendientes de validar* y conviene ajustarlos cuando haya ventas cerradas con las que comparar.

## Dónde se calcula

| Qué | Dónde |
|---|---|
| Reglas y fórmula | `frontend/js/clientes-prioridad.js`, objeto `Priority` (`Priority.RULES` y `Priority.score`) |
| Quién lo usa | Panorama y Prioridades (`ClientsPriority`), Ficha (`ClientsFicha`, incluida la evolución a 30 días) y el tablero de Seguimiento (`ClientsBoard`) |
| Datos de entrada | El registro del cliente que entrega el servidor (`GET /api/v1/projects/{slug}/clients`) y sus visitas a la sala (`GET /api/v1/projects/{slug}/follow-up`) |

Se calcula **en el navegador**, cada vez que se abre una pantalla. **No se guarda** en la base: la tabla `client_score_snapshots` existe pero hoy no se usa. Si se quiere un historial real o que lo calcule el servidor, hay que moverlo a la capa de servicios.

## Reglas

Cada regla suma una sola vez. El resultado se limita al rango 0–100.

| # | Regla | Puntos |
|---|---|---|
| 1 | Entró en los últimos **2 días** | **+25** |
| 2 | Entró **4 o más veces** en los últimos 14 días | **+20** |
| 3 | Marcó interés en una tipología (o guardó una favorita en ella) | **+15** |
| 4 | Guardó favoritas: **+4 por cada ambiente**, tope **+16** | hasta **+16** |
| 5 | Recorrió **la misma tipología 2 veces o más** | **+10** |
| 6 | **Regresó** después de 3 días o más sin entrar (y ese regreso fue en los últimos 14 días) | **+10** |
| 7 | Tiene una **visita a la sala de ventas** agendada o ya realizada | **+30** |
| 8 | Lleva **más de 30 días** sin entrar | **−10** |

Máximo teórico sin la visita a la sala: 96. Con ella, se limita a 100.

### Rangos

| Rango | Puntaje |
|---|---|
| Caliente | 70 o más |
| Tibio | 40 a 69 |
| Frío | menos de 40 |

### Qué es un «ingreso»

Cada vez que el cliente abre su enlace único (evento `visita`). Los ingresos de un asesor «como el cliente» no se cuentan.

## Lo que el puntaje NO usa

Género, edad, distrito, si tiene familia ni cómo se enteró. Esos datos sirven para entender al público, no para decidir a quién se atiende primero. El puntaje lo ve solo el equipo de ventas; nunca se muestra al cliente.

## Detalles y límites conocidos

- **Evolución a 30 días (Ficha):** se recalcula como estaba el cliente en 12 fechas pasadas, usando su actividad hasta esa fecha. Para fechas pasadas el interés y las favoritas se cuentan por los eventos registrados, así que la curva es una aproximación.
- **Lo que hace un asesor «como el cliente»:** sus ingresos y tipologías vistas no cuentan, pero el interés y las favoritas que marque sí aparecen en el registro del cliente y **hoy sí suman** en las reglas 3 y 4. Pendiente de corregir: que el servidor entregue por separado lo hecho por el cliente.
- **Cómo saber si funciona:** cada semana, comparar qué % de los «calientes» agenda visita frente a los «tibios». Si no hay diferencia, ajustar las reglas. Con 30 a 50 ventas cerradas se puede reemplazar por un modelo estadístico.
- **Cambiar un valor:** editar `Priority.RULES` en `clientes-prioridad.js`; la tabla «Cómo se calcula» de Prioridades se arma sola desde ese objeto. Actualizar también este documento.
