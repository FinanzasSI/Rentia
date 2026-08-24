# Ingresos de fuente extranjera y REFIPRES (LISR)

App interna (Streamlit) para apoyar el cálculo de:

1. Ingresos de fuente extranjera obtenidos **directamente** por personas físicas y
   morales residentes en México (Título II / Título IV LISR).
2. El acreditamiento del ISR pagado en el extranjero (**Art. 5 LISR**), directo e
   indirecto.
3. La determinación de si una inversión en una entidad o figura extranjera cae en un
   **Régimen Fiscal Preferente — REFIPRES** (**Arts. 176-178 LISR**), o si en cambio
   debe tratarse como **entidad/figura transparente** (**Arts. 4-A y 4-B LISR**), y el
   ingreso gravable correspondiente en cada caso — incluyendo gastos/deducciones
   itemizados por entidad.
4. El **Ajuste Anual por Inflación** (**Arts. 44-46 LISR**, personas morales) y el
   factor utilizado.
5. **Ganancias de capital** por enajenación de bienes en el extranjero (acciones,
   títulos valor), con actualización del costo de adquisición por INPC.

Multi-cliente (SQLite), con carga de Excel/PDF —incluyendo lectura heurística de
estados de cuenta bancarios/de broker— y pantalla de revisión manual obligatoria,
y reporte descargable en Excel con desglose y explicación de cada resultado.

## ⚠️ AVISO IMPORTANTE — LEER ANTES DE USAR

Esta herramienta es un **apoyo de cálculo y organización**, construida a partir de una
lectura general del texto vigente de la LISR y de fuentes secundarias especializadas.
**No sustituye el análisis de un contador público o abogado fiscalista** para un caso
real, particularmente en:

- La calificación de si una entidad realiza "actividades empresariales" y si aplica
  la excepción del Art. 176 (sustancia económica, personal, activos).
- La determinación de la "proporción de participación" bajo las seis fracciones del
  Art. 177 (aquí se simplifica a un único porcentaje capturado manualmente).
- El acreditamiento indirecto multi-nivel (subsidiarias de subsidiarias).
- Reglas de conversión cambiaria específicas, reglas misceláneas del ejercicio, y
  cualquier reforma a la LISR posterior a la fecha de este proyecto (agosto 2026).
- La tasa de ISR de referencia para personas físicas, que en la ley es una tarifa
  progresiva (Art. 152) y no una tasa fija — aquí se captura como un parámetro que el
  usuario debe fijar con criterio (p. ej., la tasa marginal esperada).
- Las exclusiones del Art. 44 (qué cuenta como "crédito" o "deuda" para el ajuste
  anual por inflación) — el módulo **no filtra automáticamente** acciones, divisas
  extranjeras, créditos con partes relacionadas en el extranjero, anticipos de
  clientes ni pasivos ligados a partidas no deducibles; el usuario debe capturar
  únicamente los saldos que la ley reconoce.
- Los ajustes del Art. 124 al costo de adquisición de acciones (CUFIN, pérdidas
  fiscales de la emisora durante el periodo de tenencia) — **no se modelan**, porque
  ese mecanismo aplica a acciones de emisoras **mexicanas** (CUFIN es un concepto
  corporativo mexicano) y no a acciones/bienes de emisoras extranjeras.
- La extracción heurística de estados de cuenta en PDF (por palabras clave y
  encabezados de tabla) puede pasar por alto renglones o clasificar mal alguno,
  sobre todo en estados de cuenta con formatos poco comunes — **siempre debe
  revisarse y corregirse** antes de guardar, como con cualquier otra carga de
  archivo en esta herramienta.

Antes de usar cualquier resultado de esta herramienta en una declaración, una
consulta a un cliente, o cualquier documento con efectos fiscales reales,
**se debe validar contra el texto vigente de la LISR, las Resoluciones Miscelánea
Fiscal aplicables, y el criterio de un profesional autorizado.**

## Arquitectura

```
refipres_app/
├── app.py              # Interfaz Streamlit (multi-cliente, captura, cálculo, reporte)
├── db.py                # Persistencia SQLite (clientes, ingresos, entidades, gastos,
│                        #   ganancias de capital, ajuste por inflación)
├── acceso.py             # Puerta por contraseña compartida (sólo donde se configura)
├── seed_demo.py          # Escenario inventado para la instancia publicada
├── catalogos.py          # Catálogo ISO de países, captura de porcentajes y la cascada
│                        #   de régimen 4-A / 4-B / 176 que ordena la pantalla de entidades
├── extractor.py          # Lectura semi-automática de Excel/PDF (siempre con revisión manual)
├── movimientos.py        # Lectura GENÉRICA de estados de cuenta a nivel de movimiento,
│                        #   con conciliación contra los totales del propio documento
├── clasificacion.py      # Reglas que mandan cada movimiento a ingreso/gasto/ignorar,
│                        #   y aprenden de las correcciones del usuario
├── report.py             # Generación del reporte Excel con desglose y citas
├── engine/               # Motor de cálculo puro (sin dependencias de UI) — el corazón del sistema
│   ├── models.py          # Contribuyente, IngresoFuenteExtranjera, EntidadExtranjera,
│   │                      #   GastoEntidadExtranjera, GananciaCapitalExtranjera, AjusteInflacionInput
│   ├── foreign_income.py  # Acumulación de ingresos directos del extranjero
│   ├── credit_art5.py     # Acreditamiento directo/indirecto y límite global (Art. 5)
│   ├── refipres.py        # Transparencia (4-A/4-B) + REFIPRES (176-178)
│   ├── inflation.py       # Ajuste Anual por Inflación (Arts. 44-46, personas morales) + factor Art. 6
│   ├── capital_gains.py   # Ganancias de capital con costo actualizado por INPC
│   ├── tipo_cambio.py     # Tabla de tipo de cambio por fecha (consulta con retroceso a día hábil)
│   ├── lotes_extranjeros.py # Cap. IV: arma ganancias de capital lote-por-lote desde el detalle
│   │                      #   de un 1099-B (u origen equivalente), convirtiendo cada lote a pesos
│   │                      #   con el TC de SU PROPIA fecha — no usa el neto en USD del 1099-B
│   ├── cap_ix_fisica.py   # Cap. IX Otros ingresos (personas físicas): interés + resultado
│   │                      #   cambiario + ajuste por inflación de saldo promedio mensual
│   ├── dividendos_cap_ix.py # Cap. VIII/Art. 140: dividendos de fuente extranjera + 10% adicional
│   └── calculator.py      # Orquestador: junta todo en un resultado consolidado
├── tests/                # Pruebas unitarias (pytest) — 52 casos, cubren cada regla
└── requirements.txt
```

El motor de cálculo (`engine/`) está deliberadamente separado de la interfaz: es
código Python puro, testeable de forma aislada, para que la lógica fiscal se pueda
auditar y corregir sin tocar la aplicación web.

## Instalación y ejecución

### Para el usuario final (doble clic)

- **Windows**: doble clic en `Iniciar_Rentia.bat` (en la carpeta raíz del proyecto).
- **Mac**: doble clic en `Iniciar_App.command`.

La primera vez tarda 1-2 minutos porque prepara el entorno e instala las
dependencias; después abre directo. El lanzador también crea la base de datos
si todavía no existe.

Requiere Python 3 instalado. En Windows, al instalarlo hay que marcar la casilla
**"Add python.exe to PATH"**, o el lanzador no lo encontrará.

### Para desarrollo

```bash
cd refipres_app
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt   # Windows
# source .venv/bin/activate && pip install -r requirements.txt  # Mac/Linux

.venv\Scripts\python.exe db.py                    # crea la base de datos SQLite vacía
.venv\Scripts\python.exe -m streamlit run app.py  # abre la app en el navegador
```

Para correr las pruebas unitarias del motor de cálculo:

```bash
.venv\Scripts\python.exe -m pytest tests/ -v
```

Las versiones de `requirements.txt` están **fijadas** a las probadas
(Python 3.11 + Streamlit 1.62 + pandas 3.0.5, 24-ago-2026). No conviene
"actualizarlas por actualizar": una versión nueva de Streamlit o pandas puede
romper la app en la máquina del despacho sin que nadie haya tocado el código.

### Dónde viven los datos

La base SQLite se crea en `refipres_app/data/refipres.db`, en el disco local.
**No se versiona en git** (está en `.gitignore`) porque contiene información
fiscal de clientes. Para respaldarla basta con copiar ese archivo.

## Instancia de demostración publicada

Además del uso local, hay una configuración pensada para publicar la herramienta y
recoger opiniones sin exponer información de clientes.

### Cómo se enciende

Todo depende de dos secretos, que **nunca** viven en el repositorio:

```toml
# .streamlit/secrets.toml  — en local; en Community Cloud va en Settings → Secrets
password = "la-clave-que-compartas"
demo = true
```

- **Sin `password`, no hay puerta.** Es deliberado: en la máquina del despacho la app
  sigue abriendo directo, sin estorbar. La puerta sólo aparece donde se configura.
- **Con `demo = true`**, la app siembra un escenario inventado cuando la base amanece
  vacía y muestra un cintillo permanente advirtiendo que los datos no son reales y
  que lo capturado no se conserva.

`seed_demo.py` **nunca pisa una base que ya tenga datos**, así que ejecutarlo por
error en local no borra el trabajo del despacho.

### Qué trae el escenario de demostración

Cuatro entidades elegidas para que se vean las tres rutas del análisis: una opaca en
jurisdicción de baja imposición (REFIPRES), una LP estadounidense transparente
(Art. 4-B), una sociedad española administrada desde México (Art. 4-A) y una opaca
pero operativa y con impuesto alto (para ver un "no REFIPRE"). Más ingresos directos,
gastos itemizados y una ganancia de capital, de modo que la pestaña 5 llegue a un
resultado completo.

### Los límites de esto — leer antes de publicar

La puerta es **una contraseña compartida**: sin usuarios, sin roles y sin registro de
quién entró. Alcanza para enseñar la herramienta a un grupo de revisores con datos
inventados. **No alcanza para operar con información fiscal real en internet**; eso
exigiría autenticación por usuario, cifrado en reposo y una base que no viva en el
disco efímero del contenedor.

Y ese es el otro límite: en Streamlit Community Cloud el disco se borra cada vez que
el contenedor se reinicia, así que la base SQLite se vacía sola y el escenario se
vuelve a sembrar. Para una demo es incluso conveniente —siempre amanece limpia— pero
significa que **esa instancia no sirve para trabajar**, sólo para probar y opinar.
El trabajo real sigue siendo local, con `Iniciar_Rentia.bat`.

## Resumen de las reglas implementadas (con cita legal)

### 1. Ingresos de fuente extranjera directos
Se acumulan por tipo de ingreso y por país (Título II para personas morales — se
acumula la totalidad de los ingresos, Art. 16; Título IV para personas físicas, según
el capítulo que corresponda al tipo de ingreso).

### 2. Acreditamiento — Art. 5 LISR
- **Límite por "bolsa"**: el impuesto pagado en el extranjero sobre un ingreso no es
  acreditable más allá del ISR mexicano que correspondería a ese mismo ingreso
  (`ingreso × tasa ISR México`).
- **Límite global**: adicionalmente, la suma de acreditamientos no puede exceder el
  ISR mexicano atribuible, en proporción, a la totalidad de ingresos de fuente
  extranjera del ejercicio.
- **Acreditamiento indirecto** (dividendos de sociedades extranjeras): se prorratea
  el ISR corporativo pagado por la sociedad extranjera en la proporción que el
  dividendo representa de su utilidad fiscal, sujeto a un porcentaje mínimo de
  tenencia accionaria (parametrizable, default 10% — **confirmar el porcentaje y
  periodo de tenencia exigidos para el caso concreto**).

### 3. Transparencia fiscal — Arts. 4-A y 4-B LISR
- **Art. 4-A**: si la entidad extranjera tiene su administración principal del
  negocio o sede de dirección efectiva en México, tributa como persona moral
  residente en México (Títulos II-VI) — queda fuera del análisis de 4-B/REFIPRES.
- **Art. 4-B**: si la entidad/figura es fiscalmente transparente en su país de
  constitución (y no cae en el supuesto anterior), el contribuyente acumula
  directamente su proporción de la utilidad fiscal de la entidad (calculada
  conforme a Título II) **en el ejercicio en que se genera**, sin importar la tasa
  que haya pagado la entidad ni si hubo distribución. **No se analiza bajo
  REFIPRES** en este caso (fuentes especializadas consultadas indican que 4-B
  tiene prioridad sobre 176-178 cuando hay transparencia).

### 4. REFIPRES — Arts. 176-178 LISR (solo para entidades "opacas")
- **Prueba de tasa (Art. 176, primer párrafo)**: se consideran REFIPRES los
  ingresos no gravados en el extranjero, o gravados con un ISR efectivo inferior al
  **75%** del ISR que se causaría en México sobre esos mismos ingresos.
- **Ingresos pasivos** (Art. 176, segundo párrafo): intereses, dividendos, regalías,
  ganancias en enajenación de acciones/títulos/bienes intangibles, ganancias en
  operaciones financieras derivadas, comisiones y mediaciones, ingresos por
  servicios prestados fuera del país, y arrendamiento.
- **Excepción de actividad empresarial**: no se consideran REFIPRES los ingresos de
  una entidad que realice actividades empresariales, **salvo** que sus ingresos
  pasivos representen más del **20%** de sus ingresos totales, o que más del **50%**
  de sus ingresos provengan de fuente de riqueza en México / sean deducciones
  autorizadas de partes relacionadas en México (en cuyo caso la excepción no aplica).
- **Determinación del ingreso gravable (Art. 177)**: utilidad fiscal de la entidad
  extranjera (calculada conforme a reglas de Título II) × porcentaje de
  participación directa/indirecta del contribuyente. El artículo 177 contempla seis
  fracciones distintas para calcular esa participación (promedio de tenencia,
  porcentaje más alto en activos/utilidades, control efectivo, etc.); **este
  proyecto simplifica todo eso a un único porcentaje capturado manualmente** — para
  estructuras con participación variable durante el ejercicio o control indirecto
  complejo, debe recalcularse conforme al artículo 177 completo.
- **Acreditamiento del impuesto pagado por la entidad** (Art. 177, último párrafo):
  en los mismos términos del Art. 5, proporcional a la participación.
- **Declaración informativa (Art. 178)**: obligación de presentar en febrero de cada
  año una declaración informativa sobre inversiones en REFIPRES — **no
  automatizada en esta versión**, queda como pendiente si se requiere.

### 5. Ajuste Anual por Inflación — Arts. 44-46 LISR (solo personas morales)
- **Factor de ajuste anual (Art. 44, fracción III)**: `(INPC de diciembre del
  ejercicio / INPC de diciembre del ejercicio inmediato anterior) - 1`. El factor
  siempre se muestra junto con el resultado, para que pueda verificarse.
- **Saldo promedio anual**: promedio de los saldos de créditos (y, por separado, de
  deudas) al último día de cada uno de los meses del ejercicio.
- **Resultado**: si el saldo promedio de deudas es mayor al de créditos, la
  diferencia × factor es un **ajuste acumulable**; si el saldo promedio de créditos
  es mayor, la diferencia × factor es un **ajuste deducible**.
- Este ajuste es un mecanismo general de Título II (no depende de que el
  contribuyente tenga ingresos de fuente extranjera) — por eso se muestra y reporta
  **por separado** del total de ingreso gravable de fuente extranjera, en vez de
  sumarse a él.
- Ver las limitaciones sobre qué cuenta como "crédito"/"deuda" en el aviso al
  inicio de este documento.

### 6. Ganancias de capital en el extranjero — Art. 6 / Art. 124 LISR (simplificado)
- **Factor de actualización (Art. 6)**: `INPC del mes de enajenación / INPC del mes
  de adquisición`, aplicado al costo comprobado de adquisición.
- **Ganancia gravable** = ingreso de enajenación − costo de adquisición actualizado
  − gastos de la operación (notariales, comisiones, etc.).
- Estas ganancias **sí se suman** al total de ingreso gravable de fuente
  extranjera, porque son, en sí mismas, ingreso de fuente extranjera.
- **No se modelan** los ajustes adicionales del Art. 124 (CUFIN, pérdidas fiscales
  de la emisora durante el periodo de tenencia) — ese mecanismo es específico de
  acciones de emisoras **mexicanas** y no aplica a bienes/acciones extranjeras, que
  es el supuesto que cubre esta herramienta.
- **`lotes_extranjeros.py`**: cuando la fuente es un 1099-B (o equivalente) con el
  detalle de cada lote (fecha de compra, fecha de venta, producto y costo en la
  moneda de la cuenta), este módulo convierte CADA lote a pesos con el tipo de
  cambio de su propia fecha (Art. 20 CFF: el del día hábil bancario anterior a la
  operación) y arma los `GananciaCapitalExtranjera` correspondientes. **No usa el
  resultado neto en dólares que reporta el 1099-B** — ese neto responde a reglas de
  EE.UU. (wash sale, clasificación short/long term) ajenas a la LISR, y al no
  convertir cada lote por separado, ignora por completo el efecto cambiario que sí
  es relevante para el cálculo mexicano.
- **`tipo_cambio.py`**: tabla fecha → tipo de cambio, con búsqueda que retrocede al
  día hábil anterior más reciente capturado. Los valores deben cargarse de la
  fuente oficial (Banxico SIE, cuadro CF102, columna "Fecha de liquidación" — esa
  serie ya viene desfasada un día hábil respecto al FIX, así que se usa
  directamente en la fecha de la operación, sin desfasarla otra vez).

### 7. Cap. IX Otros ingresos, personas físicas (interés + cambiario + inflación)
- **`cap_ix_fisica.py`** — distinto del ajuste de los Arts. 44-46 (que es solo para
  personas morales, ver punto 5). Para una persona física con cuentas/inversiones
  en moneda extranjera, bajo la opción simplificada que en la práctica se cita como
  Art. 221 o Art. 239 del RLISR (**confirmar el número exacto para el caso
  concreto** — es una de las dudas abiertas del expediente que originó este
  módulo), se calculan dos componentes a partir del saldo promedio mensual en USD:
  - **Resultado cambiario** = saldo promedio USD × (TC de cierre del ejercicio − TC
    de cierre del ejercicio anterior).
  - **Ajuste por inflación** = (saldo promedio USD × TC de cierre del ejercicio
    anterior) × factor de ajuste anual (INPC dic. actual / INPC dic. anterior − 1),
    por analogía con el Art. 44.
  - El interés del periodo se captura y convierte aparte (normalmente viene directo
    de un 1099-INT o equivalente).
  - Esta es una aproximación documentada, no una fórmula oficial confirmada —
    revísese siempre contra el criterio del despacho/SAT para el caso real.

### 8. Cap. VIII / Art. 140 — Dividendos de fuente extranjera
- **`dividendos_cap_ix.py`**: acumula los dividendos (convertidos a pesos al tipo de
  cambio de su fecha de pago) y calcula el **10% adicional** del Art. 140,
  penúltimo párrafo. Este proyecto asume, siguiendo el criterio ya usado en el
  expediente que originó este módulo, que el 10% adicional también aplica a
  dividendos de sociedades **extranjeras** — el texto del artículo se refiere en
  forma expresa a personas morales residentes en México, así que este punto debe
  confirmarse para el caso concreto antes de presentarse.
  - El impuesto extranjero retenido sobre el dividendo se calcula aparte (no se
    resta del ingreso acumulable) para alimentar el acreditamiento del Art. 5.

## Catálogo de entidades extranjeras

La pantalla de entidades captura **sólo lo que define el régimen** de cada una:
nombre, país (catálogo ISO 3166-1), las dos preguntas de los Arts. 4-A y 4-B, y el
porcentaje de participación. Las cifras financieras —ingresos, deducciones, impuesto
pagado, tasa efectiva— no se capturan a mano: llegan por la carga de archivos y se
muestran en la ficha de la entidad como sólo lectura, para ver qué tan completa está
antes de calcular.

### La cascada es la pantalla

Los tres artículos no son opciones paralelas, son escalones que se cortan entre sí:
si hay sede de dirección efectiva en México manda el **Art. 4-A** y la entidad deja
de analizarse bajo 4-B y bajo REFIPRES; sólo si no la hay se pregunta por la
transparencia (**Art. 4-B**); y sólo si tampoco es transparente la entidad es opaca y
entra a los **Arts. 176-178**.

Esa cascada gobierna la interfaz, no sólo el cálculo: la casilla de transparencia se
deshabilita al marcar sede en México, y un panel de "ruta fiscal" muestra en vivo
—mientras se captura— en qué escalón cayó la entidad y cuáles quedaron sin evaluar.
`catalogos.regimen_aplicable` implementa esa cascada y hay una prueba que verifica
que **no contradiga** a `engine.refipres.clasificar_entidad`: si algún día divergen,
las pruebas fallan.

### Porcentaje de participación

El campo acepta `35` y `35%` por igual, y siempre devuelve en pantalla cómo interpretó
lo capturado. Un valor entre 0 y 1 sin signo de porcentaje —`0.35`— se lee al pie de
la letra como 0.35% y se marca como ambiguo, ofreciendo la otra lectura (35%). No se
adivina en ninguna de las dos direcciones: un error de factor 100 aquí se arrastra
hasta el ingreso gravable del Art. 177.

### Editar no destruye

El guardado de una entidad es un `UPDATE` sobre su `id`. La versión anterior de esta
pantalla borraba todas las entidades del contribuyente y las reinsertaba en cada
guardado, lo que cambiaba sus `id` y arrastraba en cascada sus gastos itemizados y
todo lo cargado desde estados de cuenta. Borrar una entidad ahora es una acción
aparte, explícita, que pide escribir su nombre para confirmar.

## Carga de estados de cuenta

Hay dos lectores distintos, para dos problemas distintos:

- **`extractor.py`** busca renglones que *ya son* ingresos de fuente extranjera, por
  palabra clave (interest, dividend, royalty…). Sirve para un estado de cuenta de
  broker, donde eso es exactamente lo que aparece.
- **`movimientos.py` + `clasificacion.py`** leen **todos** los movimientos de
  cualquier estado de cuenta (banco o tarjeta, PDF o CSV) y después los clasifican.
  Es lo que hace falta para la cuenta de una entidad extranjera operativa, donde los
  renglones son cobros a clientes y gastos, no intereses ni dividendos.

### Conciliación: por qué se puede confiar en la lectura

Un estado de cuenta trae sus propias sumas de control (saldo inicial, total de
depósitos, total de retiros, saldo final). El lector las extrae y las compara contra
lo que leyó. Si cuadra, lo dice; si no, informa la diferencia exacta en vez de
presentar una lectura incompleta como si estuviera bien. Esa es la diferencia entre
"creo que leí el PDF" y "leí 28 de 28 movimientos y la suma coincide al centavo con
lo que declara el banco".

Si el PDF es una **imagen escaneada** no hay texto que leer y haría falta OCR, que no
está incluido: en ese caso hay que pedir el estado de cuenta en CSV.

### Los cuatro destinos, y por qué `ignorar` es el más importante

Cada movimiento va a `ingreso_entidad`, `gasto_entidad`, `ingreso_directo` o
`ignorar`. Este último existe porque hay movimientos que **no son ni ingreso ni
gasto**, y tratarlos como tales produce números equivocados:

- El **pago de la tarjeta de crédito** que aparece en la cuenta de cheques es la
  liquidación de un saldo, no un gasto. Los gastos reales están en el estado de
  cuenta de esa tarjeta; si se cargan los dos documentos y el pago se trata como
  gasto, el mismo dinero se deduce dos veces.
- Un **depósito no es automáticamente ingreso acumulable**: puede ser un préstamo,
  una aportación de capital o un traspaso entre cuentas propias.

Lo que las reglas no reconocen queda como `sin_clasificar` y **bloquea el guardado**,
en lugar de descartarse en silencio: un movimiento sin destino sería un ingreso o un
gasto que se queda fuera del cálculo sin que nadie lo note.

### Reglas que aprenden

Cuando el usuario clasifica a mano un comercio que el catálogo no reconoció, la
decisión se guarda en `reglas_clasificacion` y se aplica sola en el siguiente estado
de cuenta. Las reglas del usuario ganan sobre el catálogo base, para que una
corrección nunca sea revertida. El comercio se identifica por su nombre normalizado
—"3180 Johnny Rockets Ho ••6358" → "johnny rockets ho"— así que la regla sigue
funcionando aunque cambien el folio o el número de tarjeta.

### Lo que un estado de cuenta no puede decir

Un estado de cuenta bancario muestra **flujo de efectivo**, no resultado fiscal. Para
determinar la utilidad de una entidad extranjera conforme a Título II hace falta su
estado de resultados o su balanza de comprobación. Además, el análisis de REFIPRES
necesita datos que ningún banco reporta: porcentaje de participación, si la entidad
es transparente en su país de constitución, y el impuesto que pagó en el extranjero.
Esos se capturan en la pestaña 2.

## Fuentes consultadas durante el desarrollo

- [Artículo 5 de la Ley del Impuesto Sobre la Renta — SDV Asesores](https://sdv.com.mx/compendio/ley-isr/articulo-5/)
- [Artículo 176 LISR 2026: Regímenes Fiscales Preferentes (REFIPRES) — SDV Asesores](https://sdv.com.mx/compendio/ley-isr/articulo-176/)
- [Artículo 177 LISR — leyes-mx.com](https://leyes-mx.com/ley_del_impuesto_sobre_la_renta/177.htm)
- [Artículo 178 LISR — leyes-mx.com](https://leyes-mx.com/ley_del_impuesto_sobre_la_renta/178.htm)
- [Artículo 4-B de la Ley del Impuesto Sobre la Renta — leyes-mx.com](https://leyes-mx.com/ley_del_impuesto_sobre_la_renta/4-B.htm)
- [Nuevas disposiciones para inversiones en el extranjero: Transparencia fiscal 4-A y 4-B LISR — impuestos.info](https://impuestos.info/nuevas-disposiciones-para-inversiones-en-el-extranjero-transparencia-fiscal-4-a-y-4-b-lisr/)
- [Artículo 44 de la Ley del Impuesto Sobre la Renta — SDV Asesores](https://sdv.com.mx/compendio/ley-isr/articulo-44/)
- [Artículo 124 de la Ley del Impuesto Sobre la Renta — SDV Asesores](https://sdv.com.mx/compendio/ley-isr/articulo-124/)
- [Ley del Impuesto Sobre la Renta — texto oficial, Cámara de Diputados](https://www.diputados.gob.mx/LeyesBiblio/pdf/LISR.pdf)

Se recomienda contrastar siempre contra el texto oficial del DOF/Diputados antes de
confiar en los porcentajes y supuestos aquí codificados, ya que las fuentes
secundarias usadas para acelerar el desarrollo pueden resumir o simplificar el texto
legal.

## Próximos pasos sugeridos (no incluidos en esta primera versión)

- Extracción heurística aún más robusta para estados de cuenta con formatos poco
  comunes (multi-columna, escaneados/imagen sin texto seleccionable — estos
  requerirían OCR, no incluido aquí).
- Implementación completa de las seis fracciones del Art. 177 para la proporción de
  participación.
- Módulo de la declaración informativa anual de REFIPRES (Art. 178).
- Filtrado automático (o al menos advertencias) de las partidas excluidas del
  cálculo de créditos/deudas del Art. 44 (acciones, divisas extranjeras, etc.).
- Exportar el reporte también en PDF, además de Excel.
- Autenticación / control de acceso si se va a usar en red compartida del despacho.
