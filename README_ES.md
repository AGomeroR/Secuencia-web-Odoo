# 🎯 Optimizador de Secuencias de Sitio Web para Odoo

Optimiza automáticamente el orden de visualización de productos en tu tienda eCommerce de Odoo basándose en la completitud de información y el rendimiento de ventas.

Esta utilidad Python analiza todos los productos en tu instancia de Odoo y asigna inteligentemente valores de `website_sequence`, priorizando productos que están activos, publicados, tienen información completa de eCommerce (categorías, imágenes, descripciones) y demuestran un buen rendimiento de ventas.

**Estado**: Listo para Producción | **Python**: 3.7+ | **Versión**: 2.0.0

---

## Tabla de Contenidos

- [Características Principales](#características-principales)
- [¿Por qué Usar Esta Herramienta?](#por-qué-usar-esta-herramienta)
- [Requisitos Previos](#requisitos-previos)
- [Instalación](#instalación)
- [Configuración](#configuración)
- [Uso](#uso)
- [Cómo Funciona](#cómo-funciona)
- [Salidas y Reportes](#salidas-y-reportes)
- [Solución de Problemas](#solución-de-problemas)
- [Autor](#autor)

---

## Características Principales

- ✅ **Stock primero**: Los productos disponibles para comprar siempre van por delante de los que no tienen stock
- ✅ **Solo lo que muestra la tienda**: Ordena los productos activos, vendibles y publicados; los archivados y despublicados no se reordenan
- ✅ **Sin secuencias compartidas**: Los productos ocultos que estén dentro del rango visible se mueven antes de escribir los visibles
- ✅ **Criterios de Preparación eCommerce**: Categorías públicas, imágenes y descripción web (`website_description` o `description_ecommerce`)
- ✅ **Rendimiento de Ventas**: Facturación o unidades vendidas en los últimos N días, de pedidos confirmados (`sale.report`)
- ✅ **Modo de Prueba con vista previa por categoría**: Mira el top 20 de cualquier categoría antes de escribir nada
- ✅ **Actualización en una sola pasada y solo de cambios**: Cada producto se escribe una vez, solo si cambia de posición, empezando por los mejores
- ✅ **Escrituras rápidas por bloques**: ~1000 productos por llamada (unos 50 productos/s en vez de ~4/s), con reintentos automáticos
- ✅ **Lecturas ligeras**: Imágenes y descripciones se comprueban con dominios de búsqueda, nunca se descargan
- ✅ **Registro Completo**: Logging detallado en archivo y reportes JSON con marca de tiempo

---

## ¿Por qué Usar Esta Herramienta?

### El Problema
Muchas instancias de Odoo tienen productos ordenados aleatoriamente o por ID, lo que significa que productos incompletos o inactivos pueden aparecer antes que productos listos para la venta con información completa.

### La Solución
Este optimizador asegura que tus mejores productos - aquellos que están activos, publicados, tienen imágenes atractivas, descripciones completas, categorías apropiadas y buen historial de ventas - aparezcan primero en tu sitio web.

### Beneficios
- 📈 **Mayor Tasa de Clics**: Productos de alta calidad aparecen primero
- 🎯 **Mejor SEO**: Orden consistente y basado en calidad
- ⚡ **Manejo Automático**: Optimiza TODOS los productos, no solo los publicados
- 📊 **Decisiones Basadas en Datos**: Usa métricas reales de ventas para priorizar

---

## Requisitos Previos

### Requisitos del Sistema
- **Python 3.7 o superior** instalado en tu sistema
- **pip** (gestor de paquetes de Python)
- Acceso para crear y editar archivo `.env`

### Requisitos de Instancia Odoo
- **Odoo v14+** (o cualquier versión compatible con API XML-RPC)
- **Cuenta de usuario** con permisos de escritura en `product.template`
- **Autenticación con API Key** habilitada y generada
- Acceso a los siguientes campos de producto:
  - `website_sequence` (campo a optimizar)
  - `website_published` (estado de publicación)
  - `active` (estado activo/inactivo)
  - `public_categ_ids` (categorías de eCommerce)
  - `image_1920` (imagen del producto)
  - `website_description` (descripción del sitio web)
  - `sales_count` (contador de ventas)

### Requisitos de Red
- Acceso HTTPS saliente a tu instancia de Odoo
- Conexión a internet estable (especialmente para bases de datos grandes)

---

## Instalación

### Paso 1: Clonar o Descargar el Proyecto

```bash
# Si usas git
git clone <url-del-repositorio>
cd "Secuencia sitio web"

# O descarga manualmente y extrae los archivos
```

### Paso 2: Crear Entorno Virtual (Recomendado)

```bash
# En Windows
python -m venv venv
venv\Scripts\activate

# En macOS/Linux
python3 -m venv venv
source venv/bin/activate
```

### Paso 3: Instalar Dependencias

```bash
pip install -r requirements.txt
```

### Paso 4: Verificar Instalación

```bash
python website_sequence_optimizer.py --help
```

Deberías ver el mensaje de ayuda con las opciones disponibles.

---

## Configuración

### Generar API Key de Odoo

1. Inicia sesión en tu instancia de Odoo como administrador
2. Navega a **Configuración > Usuarios y Compañías > Usuarios**
3. Selecciona tu cuenta de usuario
4. Desplázate a la sección **"Tokens de Acceso"** o **"Access Tokens"**
5. Haz clic en **"Nuevo Token"** o **"New Token"**
6. Ingresa una descripción (ej: "Optimizador de Secuencias")
7. **Copia el valor del token** (solo se muestra una vez)

### Crear Archivo .env

Crea un archivo llamado `.env` en el directorio del proyecto con el siguiente contenido:

```env
ODOO_URL=https://tu-instancia.odoo.com
ODOO_DB=nombre_base_datos
ODOO_USER=tu_usuario
ODOO_API_KEY=tu_api_key
```

**Reemplaza los valores**:
- `ODOO_URL`: URL completa de tu instancia Odoo (incluye `https://`)
- `ODOO_DB`: Nombre exacto de tu base de datos
- `ODOO_USER`: Tu nombre de usuario o correo electrónico
- `ODOO_API_KEY`: El token que generaste en el paso anterior

### Notas Importantes de Seguridad

- ⚠️ **NUNCA** comprometas el archivo `.env` en control de versiones (Git)
- ⚠️ Mantén tu API Key segura - regénera si se expone
- ⚠️ Verifica que el formato de URL incluya el protocolo (`https://`)
- ✅ El archivo `.gitignore` ya está configurado para proteger `.env`

---

## Uso

### Uso Básico

```bash
python website_sequence_optimizer.py
```

Esto ejecutará la optimización completa y aplicará los cambios a tu instancia de Odoo.

### Modo de Prueba (Dry-Run)

```bash
python website_sequence_optimizer.py --dry-run
```

Previsualiza todos los cambios sin aplicarlos. **Siempre recomendado para la primera ejecución.**

### Modo Detallado (Verbose)

```bash
python website_sequence_optimizer.py --verbose
```

Muestra logging extendido con métricas detalladas de preparación eCommerce.

### Combinación Recomendada (Primera Ejecución)

```bash
python website_sequence_optimizer.py --dry-run --verbose
```

Esto te permite ver exactamente qué cambios se harán antes de aplicarlos.

### Opciones de Línea de Comandos

| Opción | Forma Corta | Descripción |
|--------|-------------|-------------|
| `--dry-run` | - | Previsualizar cambios sin aplicarlos a Odoo |
| `--verbose` | `-v` | Mostrar el top 20 del ranking |
| `--sales-metric revenue\|units` | - | Ordenar ventas por facturación (por defecto) o por unidades vendidas |
| `--sales-days N` | - | Ventana de ventas en días (por defecto 365) |
| `--workers N` | - | Llamadas en paralelo (por defecto 2) |
| `--batch-size N` | - | Productos por llamada de escritura / ejecución de la acción de servidor (por defecto 1000) |
| `--no-server-action` | - | Escribir los productos visibles uno a uno en vez de con una acción de servidor temporal (lento) |
| `--preview-category ID` | - | Mostrar el top 20 de productos publicados de una categoría eCommerce (p. ej. `277` = Pianos digitales) |

### Flujo de Trabajo Recomendado

```bash
# 1. Primera vez: previsualizar con verbose
python website_sequence_optimizer.py --dry-run --verbose

# 2. Revisar la salida y el reporte JSON generado

# 3. Si todo se ve bien, ejecutar para aplicar cambios
python website_sequence_optimizer.py --verbose

# 4. Verificar algunos productos en Odoo para confirmar
```

---

## Cómo Funciona

### Flujo de Procesamiento

```
1. Conectar a Odoo con API Key
   ↓
2. Leer los productos visibles en la tienda (activos, vendibles y publicados), solo campos ligeros
   ↓
3. Comprobar categorías, imágenes y descripciones con dominios de búsqueda
   ↓
4. Leer stock (stock.quant) y ventas de los últimos N días (sale.report)
   ↓
5. Ordenar productos según los criterios de ranking
   ↓
6. Asignar secuencias de 10 en 10 (10, 20, 30, ...)
   ↓
7. Mover al final de la base de datos los productos ocultos (archivados,
   despublicados o no vendibles) cuya secuencia cae dentro del rango visible
   ↓
8. Escribir solo los productos visibles cuya secuencia cambia, empezando por los mejores
   ↓
9. Generar reporte JSON y actualizar el log
```

### Criterios de Ranking

Los productos visibles se ordenan por estos criterios en orden; cada uno solo desempata el anterior.

1. **Disponible para comprar.** Un producto está disponible si alguna ubicación interna, de cualquier almacén de cualquier empresa (incluido el almacén de Dropshipping), tiene cantidad positiva; si no controla inventario (servicios, consumibles); o si permite pedir sin stock. El stock negativo en una ubicación no anula el positivo en otra. **Todo producto disponible va por delante de todo producto sin stock.**
2. **Preparación eCommerce**: criterios cumplidos de 3 — categoría pública, imagen, descripción web.
3. **Ventas**, pedidos confirmados de los últimos `--sales-days` días:
   - `--sales-metric revenue` (por defecto): facturación (sin impuestos), luego unidades
   - `--sales-metric units`: unidades, luego facturación
4. **Precio de venta**, de mayor a menor, para que los productos sin historial de ventas no queden ordenados empezando por los más baratos.

Si `sale.report` no se puede agrupar, el script usa el campo `sales_count`.

### Ejemplo

```
Roland RP-107        disponible · 3/3 · 14.355 € · 22 uds  → 10
Carrillón Ángel      disponible · 3/3 ·  1.145 € · 49 uds  → 20
Cuerdas Juglar JP-40 disponible · 3/3 ·  1.004 € · 222 uds → 30
Roland FP-10         sin stock  · 3/3 ·  3.087 € · 11 uds  → detrás de todos los disponibles
```

Con `--sales-metric units` las cuerdas irían primero.

### Productos Ocultos y Secuencias Compartidas

Los productos archivados, despublicados o no vendibles no se reordenan, pero nunca deben compartir número con un producto visible. Si 4.000 productos visibles ocupan las secuencias 10–40.000 y un producto archivado tiene la secuencia 625, se mueve **antes** de escribir ningún producto visible: todos los productos ocultos dentro del rango visible pasan detrás de la secuencia más alta de la base de datos, en bloques de `--batch-size` que comparten un número por bloque (nunca se muestran, así que no necesitan número propio; los bloques mantienen el orden aproximado). Los ocultos que ya están fuera del rango no se tocan. Si alguno de estos movimientos falla, en esa ejecución no se escriben los productos visibles.

### ¿Por qué escrituras por bloques?

Cada llamada XML-RPC comprueba la API key, y Odoo hace esa comprobación lenta a propósito (alrededor de un segundo por llamada). La escritura en sí tarda solo ~20–50 ms. Con una llamada por producto el script va a ~4 productos/s.

- **Productos ocultos**: comparten un número por bloque, así que cada bloque es un único `write()`.
- **Productos visibles**: cada uno necesita su propio número. El script crea una pequeña acción de servidor, **Website Sequence Optimizer (script)**, la ejecuta una vez por bloque de `--batch-size` productos con los nuevos números en su contexto y la borra al terminar. Requiere un usuario que pueda crear acciones de servidor (Ajustes / Administración). Si no se puede crear, el script escribe producto a producto.

### ¿Por qué una sola pasada?

`website_sequence` no tiene restricción de unicidad, así que cada producto puede escribirse directamente en su posición final. La versión 1 movía primero todos los productos a una secuencia temporal y luego a la definitiva: el doble de escrituras y, durante toda la ejecución, la tienda mostraba un orden revuelto (los productos ya movidos se hundían al final). La versión 2 escribe cada producto una sola vez, solo si cambia de posición y empezando por los mejores, así que el principio de cada categoría queda bien en minutos y las siguientes ejecuciones solo tocan lo que se ha movido.

---

## Salidas y Reportes

### Archivo de Log

**Nombre**: `website_sequence_optimization.log`

- Contiene entradas con marca de tiempo de todas las operaciones
- **Modo append-only**: Se preservan ejecuciones anteriores
- Útil para auditoría y depuración
- Incluye: conexión, obtención de datos, cálculos, actualizaciones, errores

**Ejemplo de Entradas de Log**:
```
[2025-11-26 14:30:45] INFO: 🚀 Starting website sequence optimization...
[2025-11-26 14:30:46] INFO: 🔗 Connecting to Odoo...
[2025-11-26 14:30:47] INFO: ✅ Connected successfully to Odoo as user ID: 2
[2025-11-26 14:30:47] INFO: ✅ Server version: 16.0
[2025-11-26 14:30:48] INFO: 📋 Fetching ALL products (active and inactive)...
[2025-11-26 14:30:50] INFO: 📊 Total products in database: 31,312
```

### Reporte JSON

**Nombre**: `website_sequence_report_YYYYMMDD_HHMMSS.json`

Contiene resultados detallados de optimización con los siguientes campos:

- `timestamp`: Fecha y hora ISO de la ejecución
- `sales_days` / `sales_metric`: Ajustes usados en la ejecución
- `products`: Array con todos los productos visibles en orden de ranking
- `hidden_moves`: Productos ocultos movidos fuera del rango visible (`id`, `name`, `current_sequence`, `new_sequence`)
  - Para cada producto: `id`, `name`, `current_sequence`, `new_sequence`, `is_change`, `available`, `criteria_met`, `revenue`, `units`, `list_price`
- `log`: Registro completo de la ejecución

### Salida de Consola

Durante la ejecución verás:

- **Indicadores de progreso** con emojis en tiempo real
- **Estadísticas resumen**:
  - Productos visibles en la tienda
  - Productos con categorías, imágenes y descripciones
  - Productos con stock y con datos de ventas
  - Productos ocultos movidos fuera del rango visible
  - Productos con cambio de secuencia, velocidad de escritura y tiempo restante
- **Vista previa de productos** (con `--verbose` o `--preview-category`):
  - Top 20 productos con su nueva secuencia
  - Facturación y unidades vendidas, criterios cumplidos (X/3) y marca `[sin stock]`
- **Advertencias o errores** encontrados durante el procesamiento

---

## Solución de Problemas

### Problemas Comunes

#### 1. "Missing environment variables: ODOO_URL, ODOO_DB, ODOO_USER, ODOO_API_KEY"

**Causa**: Archivo `.env` no encontrado o incompleto

**Solución**:
- Verifica que el archivo `.env` existe en el directorio del proyecto
- Asegúrate de que contiene las 4 variables requeridas
- Verifica que no hay espacios alrededor del signo `=`
- El archivo debe llamarse exactamente `.env` (no `.env.txt`)

#### 2. "Authentication failed. Check your API key and credentials."

**Causa**: API key inválida, nombre de usuario o base de datos incorrectos

**Solución**:
- Regenera tu API key en Odoo (Configuración > Usuarios > tu usuario > Tokens de Acceso)
- Verifica que el nombre de usuario/email es correcto
- Confirma que el nombre de la base de datos es exacto (sensible a mayúsculas)
- Asegúrate de que la URL incluye `https://` y el dominio correcto
- **Nota**: La autenticación con contraseña NO es compatible; debes usar API Key

#### 3. "User does not have write permissions on product.template"

**Causa**: La cuenta de usuario de Odoo carece de acceso de escritura a productos

**Solución**:
- Pide al administrador de Odoo que otorgue el rol "Product Manager" o superior a tu usuario
- O crea un usuario dedicado con permisos completos de administración
- Verifica que el usuario no está restringido a compañías/almacenes específicos

#### 4. El Script Va Lento

**Causa**: Cada escritura es una llamada XML-RPC; la velocidad depende del servidor y de la red

**Solución**:
- Solo se escriben los productos que cambian de posición; las siguientes ejecuciones son mucho más rápidas que la primera
- Sube `--workers` (p. ej. 6–8) si el servidor lo aguanta; bájalo si ves timeouts o errores 502
- Ejecuta en horas de poco tráfico

#### 5. "❌ producto X: ..." en el log

**Causa**: Falló la escritura de un producto concreto (los errores de red se reintentan 3 veces)

**Solución**:
- Verifica el estado del servidor de Odoo
- Busca reglas/restricciones conflictivas en `website_sequence`
- Vuelve a ejecutar: solo se escriben los productos que siguen fuera de su sitio
- Revisa el mensaje de error completo en el log

#### 6. Algunos Productos No Se Optimizan

**Causa**: Los productos pueden tener campo `website_sequence` de solo lectura, campos faltantes, o restricciones

**Solución**:
- Verifica la configuración del producto en Odoo
- Confirma que las personalizaciones de campos no restringen actualizaciones
- Busca registros que fallaron en los logs de error
- Puedes investigar productos específicos en la interfaz de Odoo

### Depuración General

1. Ejecuta con el flag `--verbose` para salida detallada
2. Revisa el archivo de log: `website_sequence_optimization.log`
3. Revisa el reporte JSON para detalles de productos específicos
4. Ejecuta con `--dry-run` primero para ver qué cambiaría
5. Verifica las credenciales en el archivo `.env`

### Obtener Ayuda

Si necesitas asistencia adicional:
- Incluye mensajes de error completos y entradas de log relevantes
- Comparte la salida de consola y el reporte JSON (sanitiza información sensible)
- Describe tu versión de Odoo y tamaño de la base de datos
- Proporciona pasos para reproducir el problema
- Contacta: **gomex1994@gmail.com**

---

## Autor

```
Desarrollado por: Álvaro Gómez
Contacto: gomex1994@gmail.com
Versión: 1.0.0
Fecha: Noviembre 2025
```

---

**Nota**: Para reportes de errores, solicitudes de características o contribuciones, por favor contacta a **gomex1994@gmail.com**
