# HydroIDF · Software Curvas IDF 3.0
 
Aplicación web para generar curvas Intensidad–Duración–Frecuencia (IDF) a partir de series de precipitación máxima diaria de estaciones del IDEAM (Colombia). Calcula la precipitación máxima anual (M) y las intensidades con la ecuación 2.103 del Manual de Drenaje de INVIAS, detectando la región (R1 a R4) de forma automática.
 
- **Backend:** Django + Django REST Framework, pandas, NumPy, SciPy, matplotlib.
- **Frontend:** HTML, CSS y JavaScript (Leaflet y Plotly), servido por el mismo Django.
- **Datos:** archivos CSV en la carpeta `data/`. No usa base de datos.
## Requisitos
 
- Python 3.11 o superior (probado con 3.13).
- Git.
- Un navegador actual (Chrome, Edge o Firefox).
- Conexión a internet al abrir la aplicación (el mapa y las gráficas cargan librerías externas).
## Instalación y ejecución
 
Los comandos son para **Windows (PowerShell)**. En Linux o macOS cambia el paso de activación por `source venv/bin/activate` y usa `python3` si hace falta.
 
### 1. Descargar el proyecto
 
```powershell
git clone https://github.com/marasvd/hydro-idf.git
cd hydro-idf
```
 
Si no tienes Git: en la página del repositorio pulsa **Code → Download ZIP**, descomprime y abre PowerShell dentro de la carpeta `hydro-idf`.
 
### 2. Crear el entorno virtual e instalar dependencias
 
```powershell
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
```
 
Si PowerShell bloquea la activación, ejecuta una vez
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` y repite el paso.
 
### 3. Iniciar el servidor
 
```powershell
cd backend
python manage.py runserver
```
 
### 4. Abrir la aplicación
 
Entra en <http://127.0.0.1:8000/> desde el navegador. Para detener el servidor, pulsa `Ctrl + C` en la terminal.
 
## Datos de entrada
 
Para calcular una curva con datos propios, la aplicación recibe uno o varios archivos CSV de la misma estación, con estas columnas:
 
| Columna | Contenido |
|---|---|
| `CodigoEstacion` | Código IDEAM de la estación (debe existir en el catálogo) |
| `NombreEstacion` | Nombre de la estación |
| `Fecha` | Fecha de la observación |
| `Valor` | Precipitación máxima diaria (mm) |
 
Requisitos de la serie: al menos 20 años válidos (se descartan los años con más del 10 % de días faltantes, criterio OMM). La región Amazonía (R5) no está disponible porque el manual no publica sus parámetros.
 
## Pruebas automáticas
 
Con el entorno virtual activo y desde la carpeta `backend`:
 
```powershell
pip install pytest
python -m pytest cp07 cp08 -q
```
 
## Estructura del proyecto
 
```
hydro-idf/
├── backend/
│   ├── config/          # Configuración de Django
│   ├── curvas_idf/      # Aplicación: views.py, utils.py, plantillas y estáticos
│   ├── cp07/, cp08/     # Pruebas y evidencias de verificación
│   └── requirements.txt
└── data/
    ├── ideam/           # Catálogo y estaciones
    └── resultados/      # Resultados precalculados (30 estaciones)
```
 
## Limitaciones conocidas
 
Este proyecto está pensado para uso local y evaluación académica. Antes de publicarlo en un servidor deben resolverse la clave secreta y `DEBUG` (hoy fijos en `settings.py`) y actualizar algunas dependencias. El detalle está en el informe de verificación de requisitos no funcionales.
 
## Autor
 
Maria Paz Saavedra · Ingeniería de Sistemas, Universidad Cooperativa de Colombia, sede Neiva.
 
