# Cambios de Barra Profe

Regla: cada cambio que se reparta sube el número de `VERSION` y agrega una línea aquí.
Formato del número: MAYOR.MENOR.PARCHE (MAYOR: cambia cómo se usa · MENOR: función nueva · PARCHE: arreglo).

## 2.13.2
- Arreglo: en las barras instaladas antes de octubre, «Asignar lo pendiente» seguía siendo el botón de antes: revisaba
  siempre los últimos 60 días (los dos meses más recientes) y no dejaba elegir los meses. Las actualizaciones no lo
  cambiaban porque solo suman botones nuevos. Ahora queda como el actual (marcas los meses y luego eliges las clases),
  con el nombre, el ícono y el grupo que tenía. Se revisa también al abrir la barra, por si la actualización no terminó.

## 2.13.1
- Arreglo: con dos cuentas en WebClass (profesora y antigua alumna) el libro de clases devolvía al sistema antiguo
  («el libro nuevo no tomó la sesión»). WebClass cambió cómo se entra al libro: ahora pide una firma que le dice cuál de
  las cuentas usar, y la barra se la saltaba y entraba solo con el RUT. Ahora entra igual que el botón «Libro de clases»
  de WebClass: con la firma cuando WebClass la da y, si no, con el usuario de su propio formulario. Si aun así falla,
  datos\diagnostico_libro.html dice cómo entró la barra.

## 2.13.0
- Arreglo: quien tiene dos cuentas en WebClass con el mismo RUT (la de profesora y una antigua de cuando era alumna) no
  podía agendar clases ni registrar el libro: WebClass pide elegir cuenta y la barra lo tomaba como «Login fallido».
  Ahora elige sola la de profesor(a) (la de su perfil) y lo confirma antes de escribir nada. Si no puede saber cuál es,
  no entra a ninguna y guarda lo que respondió WebClass (sin la contraseña) en datos\diagnostico_login.html.
- Freno en «Asignar clases»: si un mismo día tiene más de 10 clases por asignar (más de las que caben en un día de
  colegio), casi seguro son clases guardadas en esa fecha. La vista previa lo avisa en rojo y, al continuar, pregunta
  antes de asignarlas (por defecto «No»). Sin esa confirmación la corrida se detiene sin escribir nada, también desde
  el acceso directo del escritorio o «Continuar sin vista previa». El 02/12/2026 una corrida asignó así 114 clases.
- Informe de personalidad al día con WebClass, que ahora trae su propio informe por alumna (Personalidad > Informe de
  personalidad): «Informe en» elige entre el PDF oficial de WebClass (el mismo que se imprime allá) y el Word editable
  de la barra. El PDF muestra solo lo guardado en WebClass, así que con cambios sin guardar la barra pide guardar antes.
- Arreglo: un aviso largo en esa ventana la ensanchaba hasta salirse de la pantalla; ahora va en su propia línea.
- Botón nuevo «Reducción de jornada» (indicación de UTP del 01/12/2026), de Ignacio: eliges los días (también un rango,
  «02/11 al 17/11», o varios separados por coma), los cursos y desde qué hora salen temprano; con vista previa, cada
  bloque recibe la clase «Reducción de jornada» (solo el título), el OAT y el leccionario de UTP, y repite la asistencia.
  La firma la haces tú. «Asignar clases» no asigna esa clase a las alumnas: es solo para el libro.
- «Asignar clases», de Ignacio: una unidad de plan diferenciado (PD) va a su «Electivo …» y no al curso entero; si no
  encuentra el electivo con claridad, la deja pendiente.
- Trae el planificador 1.6.3, de Ignacio: «Tipo de clase» (normal, de trabajo o de prueba, con normas del reglamento de
  evaluación en Mi perfil), el cierre respeta lo que pidas en «Indicaciones propias» y un PDF dañado ya no bota la
  planificación.

## 2.12.0
- Avisos de observaciones: elige cursos en ⚙ Ajustes → Profesor → «Avisos de observaciones del libro» (los tuyos o
  cualquiera del colegio). Mientras la barra esté abierta, cada 10 minutos mira el libro de clases (solo lectura) y avisa
  cuando otro profesor registra una observación: sale un cartelito y queda en la tarjeta «📣 Avisos» hasta marcarla
  «Listo ✓». No avisa de las que ya estaban ni de las propias, y la misma observación a varias alumnas se avisa una vez.
- Botón nuevo «Informe de personalidad»: en vez de la grilla de WebClass (un selector diminuto por celda), se responde
  alumna por alumna, con las conductas agrupadas por área y un botón por calificación (o ↑ ↓ y 1 a 4 con el teclado),
  más la observación del periodo. Lo respondido queda en el PC hasta «Guardar en WebClass», que envía solo lo que cambió
  con vista previa y lo comprueba. «Word» crea el informe de una alumna o de todo el curso en Documentos.

## 2.11.4
- Al subir recursos aparecen Religión, Inglés, Educación Física y Salud, Música y Artes Visuales (códigos leídos de
  WebClass), también para quien no ha actualizado sus cursos.
- Arreglo: «Actualizar mis cursos y unidades» no traía las asignaturas de WebClass (el formulario las carga aparte);
  ahora trae todas las del colegio.

## 2.11.3
- «Clave del colegio»: el ticket verde dice cuántas claves de IA del colegio llegaron, o que el colegio todavía no
  publica ninguna (antes prometía claves aunque no hubiera). Si no pudo traer lo del colegio por falta de internet,
  también lo dice.
- Trae el planificador 1.5.2: si quedó corriendo un planificador de antes de actualizar, se cierra solo y se abre el
  nuevo; y «Claves de IA» explica cuando el colegio todavía no publica claves.

## 2.11.2
- Arreglo: a algunos profes no les aparecía «Planificar». Pasaba si su lista de botones nunca lo tuvo (solo se
  convertía uno que ya existiera) o si la actualización no pudo instalar los complementos (pip sin internet en la red
  del colegio), porque entonces no se llegaba a arreglar los botones. Ahora:
  - la barra, al abrirse, suma los botones de fábrica que falten («Planificar», «Planificar en bloque», «Días sin
    clases»…); lo que el profe ocultó sigue oculto;
  - un error de pip ya no impide arreglar los botones, ni en la actualización en línea ni en ACTUALIZAR.bat.
- Trae el planificador 1.5.1: si faltan complementos, lo dice al tiro y ofrece instalarlos.

## 2.11.1
- Los avisos del colegio llegan más rápido: la barra revisa el buzón cada 3 minutos (antes, cada 20).
- Publicar ya no está en la barra (se quita ⚙ Ajustes → Administrador). El administrador usa una mini aplicación aparte,
  «Administrador del colegio» (carpeta `administrador\`), que no viaja con las actualizaciones.
- La clave del colegio puede ser una frase de palabras elegidas por el administrador (al menos 4, por ejemplo «tiza
  lunes guitarra volcán»): más fácil de dictar y escribir. Vale igual con o sin mayúsculas, tildes o espacios. La clave
  generada de antes sigue sirviendo, también con las barras 2.11.0.
- La barra abre el buzón en segundo plano: ya no se congela medio segundo cuando llega algo nuevo.

## 2.11.0
- Buzón del colegio: el administrador publica desde su barra y llega a todos los profes en unos minutos (la barra lo
  consulta al abrirse y cada 20 minutos). Viaja por GitHub: lo que va para todos, sin cifrar (se ve sin configurar
  nada); los mensajes a profes en particular y las claves de IA, CIFRADOS con la «clave del colegio».
  - **Mensajes** para todos o para algunos profes (por RUT o nombre): se ven hasta que el profe los marca «Listo».
  - **Avisos del día**: se ven solo ese día.
  - Aparecen arriba de la tarjeta «Hoy» (📣 Avisos) y, lo nuevo, con un cartelito una sola vez. Con la barra bloqueada
    (PIN) se avisa recién cuando el profe entra.
  - **Claves de IA del colegio**: el planificador de cada profe las usa sin poder verlas (trae el planificador 1.5.0).
- ⚙ Ajustes → Profesor → «Clave del colegio»: se pega una vez por PC (queda en el Administrador de credenciales de
  Windows) para recibir los mensajes dirigidos y las claves de IA. Antes de guardarla se revisa que abra lo publicado.
- ⚙ Ajustes → Administrador (solo en el PC con GitHub CLI y permiso en el repositorio): crear y copiar la clave del
  colegio, publicar y quitar mensajes y avisos, y publicar las claves de IA.
- Si vienes de la 2.5.4, esta versión también trae (detalle en las secciones de abajo):
  - **PIN de 4 números** en los equipos con varios profesores: la barra parte bloqueada. Si no tienes PIN o lo
    olvidaste, entras con tu contraseña de WebClass y creas uno.
  - **Días sin clases** (feriados, vacaciones): «No hubo clase ▾» en la vista previa y el botón «Días sin clases».
  - La barra cabe en una pantalla: tarjeta «Hoy» plegable, botones en grupos con ★ Favoritos y ⚙ Ajustes para todo
    (colores, letra, botones, profesor, respaldo), sin tocar archivos.
  - «Ahora / Luego» desde Mi horario de WebClass, «Mis registros» con filtros y planificador más rápido, con historial
    y envío en 3 pasos.

## 2.10.0
- Días sin clases (feriados, salidas, vacaciones): lo que marques deja de aparecer como pendiente.
  - En la vista previa de «Registrar libro», «Registrar libro pendiente» y «Asignar clases», cada fila trae
    «No hubo clase ▾»: «no hubo esta clase» o «ese día no hubo clases». Sale de la lista al tiro.
  - Botón nuevo «Días sin clases» (también en ⚙ Ajustes → Profesor y en el detalle de la tarjeta «Hoy»): ofrece los días
    que el libro muestra con bloques pendientes, deja marcar un día o un rango (unas vacaciones) con su motivo y
    deshacer lo marcado con «Quitar».
  - Lo marcado no se registra, no se asigna como tarea ni se cuenta en la tarjeta «Hoy» ni en el «Informe del mes».
    Si marcas hoy, la tarjeta dice «Hoy: sin clases».
  - «Elegir la clase» (después de registrar) ofrece también «no hubo clase» para cada bloque.
  - Se guarda por profesor en `datos\sin_clases_<cuenta>.json`.

## 2.9.0
- PIN de 4 números por profesor en los equipos con varios profesores (para no usar por error la barra de otro):
  - La barra parte bloqueada; para usarla se escribe el PIN. «Soy otro profesor» cambia a otra cuenta con su PIN.
  - Cambiar de profesor (⚙ Ajustes → Profesor) pide el PIN de quien entra.
  - Si alguien no tiene PIN todavía, o lo olvidó, entra con su contraseña de Webclass y crea uno nuevo.
  - ⚙ Ajustes → Profesor: cambiar mi PIN y bloquear la barra. La ✕ ofrece «Bloquear y esconder».
  - Bloqueada no se pueden usar los botones, Ajustes ni arrastrar archivos; el libro se sigue revisando igual.
  - Del PIN solo se guarda su huella (nunca el número). En un equipo de un solo profesor no se pide.
- Se quitan las «Notas para el asistente».
- Favoritos de fábrica: «Escala de notas» en vez de «Abrir y firmar» (los favoritos que ya elegiste no cambian).
- Un clic en la línea del libro («1 sin firmar…») o en la de ausentes muestra el detalle, como «HOY». Desde el detalle,
  «Abrir el libro en Webclass».

## 2.8.0
- La barra sirve igual a docentes sin el asistente personal:
  - «Ahora / Luego» sale de «Mi horario» de WebClass; si nunca se leyó o tiene más de una semana, se vuelve a leer solo.
    Sin ningún horario ya no dice «Hoy no hay clases».
  - Las notas para el asistente y su paso del recorrido aparecen solo si hay asistente; el atajo de teclado abre la barra.
  - «Mi horario» muestra la asignatura de cada bloque (antes, solo Orientación).
  - Las carpetas del buzón con nivel y asignatura en el nombre («5 basico Orientacion», «7 basico Musica») se
    reconocen solas, sin una lista fija.
  - Al configurar o actualizar la cuenta se leen las asignaturas que ofrece WebClass para subir recursos (Inglés,
    Artes, Música, Religión…). La tabla de siempre queda de respaldo.
- «Mis registros»: los botones «Registro del libro», «de subidas» y «de tareas» abren una ventana con pestañas, filtros
  por período, curso y estado, el detalle de la fila elegida y «Abrir en Excel».
- Arreglo: «Mi horario» actualizaba su ventana desde otro hilo al terminar de leer WebClass.
- Trae el planificador 1.4.1.

## 2.7.1
- ⚙ Ajustes → Comportamiento → «Dejarlo listo al abrir la barra»: el planificador queda corriendo en segundo plano y
  «Planificar» abre al tiro.
- Trae el planificador 1.4.0: se ve el texto mientras la IA lo escribe y arranca más rápido.

## 2.7.0
- Ajustes sin tocar archivos (⚙ → pestañas a la izquierda):
  - **Apariencia:** color (también «Claro» y «Alto contraste»), tamaño de la letra y ancho de la barra. Se aplica al
    tiro, sin cerrar la barra.
  - **Botones:** mostrar u ocultar, ★ favoritos, subir o bajar, editar nombre, ícono, grupo y ayuda, y agregar
    botones propios (página web, carpeta o archivo). «Volver a los botones de fábrica» guarda una copia de los tuyos.
  - **Comportamiento:** abrirla al pasar el mouse, cuánto espera para esconderse, dejarla fija, y cuánto dura el
    aviso al terminar una tarea (con sonido si quieres).
  - **Windows y sonido:** elegir o quitar el sonido de inicio, abrir la barra al encender el PC, atajo de teclado
    (Ctrl + Alt + una letra) y reparar accesos directos que apuntan a una carpeta que ya no existe.
  - **Profesor:** cambiar de profesor sin cerrar la barra, agregar uno nuevo y actualizar los cursos y unidades.
  - **Respaldo:** exportar e importar tu configuración en un .zip (sin contraseñas ni claves de IA).
- Configurar la cuenta ya no necesita la consola: RUT, contraseña (va directo al Administrador de credenciales de
  Windows) y nombre en una ventana; después eliges el curso del que eres profesor jefe. Se abre sola la primera vez.
- Trae el planificador 1.3.0 (historial, envío en 3 pasos, subida directa, preferencias y el color de tu barra).
  Subir al banco de recursos acepta además el tipo de WebClass (el planificador lo usa para las guías PIE).

## 2.6.0
- La barra cabe en una pantalla:
  - Cabecera fija con tu nombre, ⚙ Ajustes, 📌 y ✕.
  - Tarjeta «Hoy» plegable: una línea por tema; un clic en «HOY» muestra el detalle.
  - Notas para el asistente plegables.
  - Botones en grupos que se abren con un clic, con ★ Favoritos arriba. Clic derecho en un botón para sumarlo o
    quitarlo de favoritos.
- ⚙ Ajustes reúne el color, el cambio de profesor, las actualizaciones y la ayuda (registro, editar botones,
  recorrido). El pie de enlaces desaparece.
- La ✕ pregunta si esconder la barra (sigue revisando el libro) o cerrarla.
- La barra busca versiones nuevas al abrirse y luego cada 6 horas. El aviso aparece bajo la cabecera.
- Ventana de arrastrar archivos:
  - Niveles en orden y con tilde, con tus cursos primero (los demás, plegados).
  - Botón «Subir ahora» para subir solo lo que acabas de soltar.
- Colores y letra desde un solo lugar (`tema.py`):
  - Mejor contraste y nada en letra menor a 9 pt.
  - Paletas nuevas «Claro» y «Alto contraste».
  - Campos de texto con borde y barras de desplazamiento con los colores de la paleta.
- Abre más rápido: los grupos plegados no se arman hasta abrirlos (de 286 a 101 elementos al abrir; armar la barra
  bajó de 3,2 s a 2,1 s).
- El recorrido de bienvenida se actualizó y vuelve a aparecer una vez.

## 2.5.5
- Las ventanas de arrastrar archivos, colores, profesores, horario y «Completar mes atrasado» se ubican junto a la barra y
  siempre dentro de la pantalla. Al 150 % la de arrastrar quedaba cortada (no se veía «No volver a preguntar») y, con la
  barra a la izquierda, las otras quedaban encima de ella.
- «Completar mes atrasado» calcula los meses solo; antes eran fijos de mayo a octubre de 2026.
- Textos corregidos (tildes y la ayuda de «Cambiar color»). Al actualizar, las correcciones llegan también a los botones de
  cada docente, sin tocar lo que haya cambiado a mano.
- Una sola tabla de asignaturas para subir recursos, que también usa el planificador. Suma «Filosofía y Psicología» y
  «Programa de Integración Escolar».

## 2.5.4
- Versión de prueba de las actualizaciones en línea: no cambia nada del funcionamiento.

## 2.5.3
- Arreglo: en PC cuyo Python no confía en el certificado de GitHub («unable to get local issuer certificate») la búsqueda de actualizaciones
  fallaba aunque hubiera internet. Ahora reintenta con los certificados de `certifi` (la verificación nunca se desactiva) y, si tampoco así, explica qué hacer.

## 2.5.2
- Arreglo: la consulta de actualizaciones enviaba una cabecera que hacía que GitHub devolviera una copia vieja del aviso de versión;
  por eso una barra podía decir «ya tienes la última» con una versión nueva publicada.

## 2.5.1
- Arreglo: el pie de la barra (210 px de ancho) dejaba «Ver tour» y «Buscar actualizaciones» fuera de la vista; ahora los enlaces van en filas y todos se ven.
- Si «Buscar actualizaciones» no logra conectarse, ahora muestra el detalle técnico del error para poder diagnosticarlo.

## 2.5.0
- Nuevo enlace «Buscar actualizaciones» en el pie de la barra: consulta GitHub al momento y avisa si estás al día o si no pudo conectarse.
- Se elimina la tarea automática de las 16:00 (asignar las clases del día). El instalador ya no la crea y ACTUALIZAR.bat / INSTALAR.bat la borran
  si existía; las clases se asignan con el botón de la barra. La subida automática de recursos (cada 10 minutos) sigue igual.

## 2.4.1
- Al arrastrar archivos a la barra, la ventana también muestra con qué asignatura se subirán y deja elegirla (con «No volver a preguntar»).
  Es la misma elección de «Subir recursos» y vale para todo lo que haya en el buzón cuando corra la subida automática.

## 2.4.0
- «Subir recursos»: al subir, la ventana pregunta la asignatura (antes todo se firmaba con la del perfil o, si no se sabía, Ciencias) y trae la casilla
  «No volver a preguntar». Lo elegido se guarda por cuenta y también lo usa la subida automática; «Cambiar» vuelve a preguntar.

## 2.3.1
- La consulta de actualizaciones usa un archivo `version.json` del release en vez de la API de GitHub, que se agota con muchos profes en una misma red.

## 2.3.0
- Actualizaciones en línea: al abrirse, la barra consulta si hay un release nuevo en GitHub y, si lo hay, muestra «Hay una versión nueva»;
  con un clic descarga el paquete, comprueba su suma de verificación, guarda una copia del código actual en `respaldo_actualizacion\` y lo instala.
  No toca `personal\` ni `datos\`. Para quien publica: `python publicar.py --subir`.

## 2.2.0
- La barra (arrastrar archivos, «Subir recursos») y el planificador ahora suben también imágenes (jpg, jpeg, png), audio (mp3, wav)
  y video (mp4), además de pdf, Word, Excel y PowerPoint. La vista previa de «Subir recursos» ya incluye doc, xls y ppt.

## 2.1.0
- El botón «Planificar» abre el asistente de IA (herramienta\planificador); la ventana de antes pasó a «Planificar en bloque».
- Botón nuevo «Escala de notas». Se retiró el botón «Mensajes del equipo» (el código sigue en el programa).
- `ACTUALIZAR.bat` / `INSTALAR.bat` instalan los complementos del planificador y actualizan los botones de cada docente.
- Se muestra la versión en el pie de la barra.
- Pruebas automáticas del planificador y del instalador en `tests\`.

## 2.0.0
- Barra v2 (versión anterior a la numeración).
