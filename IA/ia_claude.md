# Introducción a claude code

Desde hace unos años venimos asistiendo a una revolución que está teniendo un impacto enorme en múltiples ramas del conocimiento humano. Hablamos de la irrupción de los modelos LLM (Large language models) de inteligencia artificial. La programación y el desarrollo de software son una de las áreas que están sufriendo un impacto mayor, algo completamente disruptivo. 

Estamos en un punto en el que la forma de trabajar cambia con una velocidad que asusta. Lo que hacíamos hace 6 meses está completamente anticuado y es posible que lo que hacemos ahora no tenga nada que ver con la manera de trabajar que tengamos en el corto plazo. Lo que antes podía llevar meses ahora puede hacerse en días.

Esto nos obliga a estar constantemente pendientes de nuevas invenciones, actualizándonos y aprendiendo a utilizar nuevas herramientas.

La herramienta más avanzada ahora mismo para el desarrollo de software es Claude Code. Claude Code tiene multitud de utilidades y puede integrarse en toda clase de herramientas. Algunas de las cosas que podemos hacer con Claude son:

+ Explorar repositorios.
+ Explicar código.
+ Generar pruebas.
+ Refactorizar archivos.
+ Ayudar a depurar errores.
+ Crear documentación.
+ Automatizar tareas repetitivas.
+ Presentaciones de diapositivas.
+ Etc...

En el contexto de Ciencia de Datos y BI, Claude Code es un asistente que puede ayudar a construir y mantener piezas de software: scripts de análisis, consultas SQL, visualizaciones, dashboards, pruebas unitarias, documentación y automatizaciones.


## Caracterísicas:


### 1. **Interfaz conversacional para desarrollo**

Claude Code permite interactuar con un modelo de lenguaje mediante instrucciones en lenguaje natural dentro del entorno de trabajo del desarrollador. Se le pueden pedir explicaciones, cambios o análisis al asistente.

Ejemplos:

+ "Explícame qué hace este archivo."
+ "¿Qué función principal contiene este módulo?"
+ "Redacta una función que permita la extracción de los titulares de la página web www.elpais.com”

### 2. **Comprensión del contexto del repositorio**

Puede trabajar sobre fragmentos aislados de código y sobre los archivos y la estructura de un proyecto. Esto le permite:

+ Identificar módulos principales.
+ Relacionar funciones entre archivos.
+ Proponer cambios coherentes con el resto del código.
+ Ayudar a entender proyectos nuevos o heredados.

### 3. **Edición y generación de código.**

Puede ayudar a:

+ Crear nuevas funciones.
+ Modificar archivos existentes.
+ Refactorizar código.
+ Corregir errores.
+ Generar pruebas unitarias.
+ Añadir documentación.
+ Migrar fragmentos de código entre lenguajes.

### 4. **Ejecución asistida de tareas**. 

En función de la configuración y los permisos, puede ayudar a ejecutar comandos relacionados con el proyecto, como:

+ Instalar dependencias.
+ Ejecutar pruebas.
+ Lintear código (estandarizar la sintaxis).
+ Compilar proyectos.
+ Verificar errores de ejecución.


### 5. **Depuración asistida**
Puede ayudar a:

+ Interpretar errores y localizar sus causas.
+ Proponer correcciones.


### 6. **Documentación y explicación de código**

Es especialmente útil para:

+ Generar READMEs.
+ Documentar funciones.
+ Explicar lógica compleja.
+ Crear guías de instalación o uso.
+ Resumir la arquitectura del proyecto.

### 7. **Personalización mediante instrucciones persistentes**

En muchos entornos, se pueden definir instrucciones generales para el asistente, por ejemplo:

+ Estilo de código preferido.
+ Frameworks a usar.
+ Convenciones de nombres.
+ Reglas de seguridad.
+ Formato de documentación esperado.
+ Esto mejora la consistencia de las respuestas en proyectos más largos.


## Posibilidades en Ciencia de Datos y Business Intelligence
Claude Code puede utilizarse para muchas tareas del ciclo de vida de un proyecto de datos:

### 1. Análisis exploratorio de datos
+ Generar scripts para cargar CSV, Excel o bases de datos.
+ Mostrar resumen descriptivo, tipos de variables, valores nulos y duplicados.
+ Crear gráficos básicos de distribución, tendencias y comparaciones.
+ Detectar anomalías evidentes en los datos.

### 2. Limpieza y transformación de datos
+ Corregir formatos.
+ Actuar sobre valores perdidos, nulos, etc.
+ Normalizar categorías.
+ Eliminar duplicados.
+ Crear valores derivados, por ejemplo ingresos = unidades * precio_unitario * (1 - descuento).
+ Documentar las transformaciones aplicadas.

### 3. Consultas SQL
+ Generar consultas SQL a partir de una descripción en lenguaje natural.
+ Explicar el significado de una consulta.
+ Optimizar o simplificar queries básicas.
+ Crear vistas o tablas intermedias para reportes.
+ Validar resultados con datos de prueba.

### 4. Visualización y dashboards
+ Generar gráficos.
+ Crear aplicaciones web simples.
+ Añadir filtros por fecha, región, producto, canal, etc.
+ Mostrar KPIs en pantalla.
+ Exportar resultados a CSV, JSON, imágenes...

### 5. Automatización y pipelines
+ Escribir scripts que ejecuten pasos repetitivos: carga, limpieza, cálculo de métricas y guardado de resultados.
+ Crear funciones reutilizables.
+ Añadir mensajes de log básicos.
+ Generar archivos de salida para reportes o dashboards.

### 6. Documentación y comunicación
+ Redactar READMEs.
+ Explicar código en lenguaje claro.
+ Generar diccionarios de datos.
+ Crear resúmenes ejecutivos con hallazgos clave.
+ Ayudar a preparar presentaciones técnicas.

### 7. Calidad del código
+ Escribir pruebas unitarias.
+ Validar tipos y rangos de variables.
+ Refactorizar código para hacerlo más legible.
+ Añadir comentarios explicativos.
+ Detectar posibles errores lógicos o de datos.

## Limitaciones y riesgos

Las inteligencias artificiales no son infalibles y pueden cometer errores. Aquí están los más típicos:

1.  ### Alucinaciones
El modelo puede generar código plausible pero incorrecto. 

**Como mitigarlo**: Ejecutar el código, revisar resultados y comparar con cálculos manuales.

2. ### Errores lógicos de análisis 
Puede calcular una métrica incorrecta aunque el código funcione. 

**Como mitigarlo**: Validar KPIs con subconjuntos pequeños de datos.


3. ### Datos desactualizados o APIs cambiantes 
Las librerías y funciones pueden cambiar. 

**Como mitigarlo**: Verificar documentación oficial y pruebas.

4. ### Privacidad 
Los prompts y archivos pueden enviarse a servicios externos según configuración. 

**Como mitigarlo**: No subir datos sensibles, personales o confidenciales. Usar datos sintéticos o públicos.

5. ### Seguridad
Un agente con permisos puede ejecutar comandos peligrosos si no se controla. 

**Como mitigarlo**: Trabajar en directorios aislados, revisar permisos y evitar credenciales expuestas.

6. ### Dependencia excesiva 
Se pueden implementar cosas sin entender que es lo que hace. 

**Como mitigarlo**: Exigir revisión crítica del código generado.

7. ### Prompt injection
Contenido malicioso dentro de archivos o datos podría influir en el modelo. 


**Como mitigarlo**: No procesar fuentes no fiables sin supervisión.

8. ### Coste y límites de uso 

Puede haber consumo de tokens, cuotas o restricciones por cuenta. 

**Como mitigarlo**: Planificar tareas pequeñas y verificar política institucional.


## ¿Qué es claude?

Un sistema de agentes de IA con muchísimas herramientas. Lo interesante es ser capaz de interrelacionar estas herramientas para optimizar procesos que de otra forma serían muy pesados.

Hay diferentes familias de modelos dentro de claude:

+ **Fable/Mythos** - Son los lenguajes más avanzados. Contexto grande. Velocidad lento. Son muy caros y su uso se cobra por token. Fable es un lenguaje orientado al público en general y Mythos es un modelo con menos restricciones de seguridad orientado a organizaciones y profesionales verificados.

+ **Opus** - Contexto grande. Velocidad lento. Caro. Bueno para razonamiento complejo, análisis profundos, etc.

+ **Sonnet** - Contexto medio. Velocidad media. Coste medio. Sirve para el día a día y la gran mayoría de las tareas.

+ **Haiku** - Contexto pequeño. Velocidad rápida. Coste bajo. Sirve para tareas masivas, de clasificación, ...

## La ventana de contexto

Es la cantidad máxima de información, medida en tokens, que el modelo puede procesar y tener en cuenta a la vez para generar una respuesta. Funciona como su memoria de trabajo o espacio de lectura activo en cada interacción: lo que está dentro de ella puede utilizarse, y lo que queda fuera no es visible para el modelo en ese momento.

La ventana de contexto incluye toda la información y las respuestas que se han hecho en una conversación con un LLM, las instrucciones de sistema, los documentos adjuntos, etc.

Un contexto muy largo no implica siempre mejores respuestas, ya que un contenido muy amplio puede significar la pérdida de precisión, detalle y aumentar significativamente el coste por uso.

Es una buena práctica intentar que las ventanas de contexto sean lo más pequeñas posibles, por lo que se recomienda crear conversaciones nuevas cada vez que necesitemos completar una tarea nueva.

## Cómo escribir buenos prompts

Imagina a la IA como una persona persona muy inteligente que acaba de llegar a un espacio, reunión, acto, etc. de nuevas.

Cosas que debe tener un buen prompt:

1. Rol o perspectiva
2. Instrucción concreta
3. Contexto
4. Ejemplos
5. Formato de salida
6. Restricciones

No todos estos elementos son obligatorios, pero en función de nuestras necesidades pueden ayudarnos a conseguir que una IA nos de el resultado que esperamos.

Otra cosa que funciona bastante bien es envolver el prompt en etiquetas html.

La diferencia entre un copilot y un agente es que el copilot autocompleta línea a línea sin entender el proyecto en su conjunto. Un agente comprende toda la estructura, ejecuta acciones y evalúa sus propios resultados.

## Glosario de términos

| Término | Definición |
| :--- | :--- |
| **Agente de IA** | Sistema capaz de planificar pasos y usar herramientas para completar tareas, no solo responder preguntas. |
| **Alucinación** | Respuesta plausible pero incorrecta o inventada por parte del modelo. En código, puede ser un script que parece correcto pero no resuelve bien el problema. |
| **API** | Interfaz de programación que permite a un software comunicarse con otro servicio, como la API de un proveedor de IA. |
| **Contexto** | Información disponible para el modelo al responder: prompt, archivos, historial conversacional o datos del proyecto. |
| **Fine-tuning** | Proceso de ajustar un modelo preentrenado con datos específicos para mejorar su rendimiento en una tarea concreta. |
| **IA generativa** | Tipo de inteligencia artificial capaz de generar contenido nuevo, como texto, código, imágenes o audio, a partir de patrones aprendidos. |
| **LLM** | *Large Language Model*. Modelo de lenguaje grande entrenado para comprender y generar lenguaje natural. |
| **MCP** | *Model Context Protocol*. Protocolo que permite conectar modelos de lenguaje con herramientas y fuentes de datos externas, según disponibilidad e implementación. |
| **Prompt** | Instrucción o entrada que se da al modelo para obtener una respuesta o acción. |
| **Prompt injection** | Técnica por la que instrucciones maliciosas incluidas en datos o archivos pueden influir indebidamente en el comportamiento del modelo. |
| **Sandbox** | Entorno aislado donde se ejecuta código para reducir riesgos de seguridad. |
| **Token** | Unidad básica en la que los LLMs procesan el texto. Puede ser una palabra completa, parte de una palabra o un símbolo. |
| **Token rate limit** | Límite de tokens o peticiones por unidad de tiempo permitido en una cuenta o servicio. |
| **Tool use / function calling** | Capacidad del modelo de invocar funciones o herramientas externas, como leer archivos, ejecutar comandos o consultar APIs. |
| **Ventana de contexto** | Cantidad máxima de tokens que el modelo puede considerar en un momento dado. |