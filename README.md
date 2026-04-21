# 💳 BancoDigital · Dashboard Streamlit + Supabase

Sistema de gestión de transacciones bancarias con visualizaciones, filtros y registro en tiempo real.

---

## 📁 Estructura del proyecto

```
bancodigital/
├── app.py                # App principal Streamlit
├── requirements.txt      # Dependencias Python
├── .env                  # Credenciales (NO subir a Git)
├── .env.example          # Plantilla de credenciales
└── supabase_schema.sql   # Schema + datos de prueba
```

---

## 🚀 Pasos de implementación

### PASO 1 — Crear proyecto en Supabase

1. Ve a https://supabase.com y crea una cuenta gratuita
2. Clic en **New Project** → dale un nombre (ej: `bancodigital`) → genera una contraseña segura → elige región **South America (São Paulo)**
3. Espera ~2 minutos a que el proyecto se aprovisione

---

### PASO 2 — Ejecutar el schema SQL

1. En tu proyecto Supabase, ve al menú lateral → **SQL Editor**
2. Haz clic en **+ New query**
3. Copia y pega TODO el contenido de `supabase_schema.sql`
4. Clic en **Run** (▶)
5. Deberías ver: `Schema creado exitosamente ✅`

Esto crea:
- Tablas: `clientes`, `cuentas`, `transacciones`, `categorias`, `transaccion_categoria`
- Vista: `vista_transacciones`
- Índices de performance
- 5 clientes, 6 cuentas y 22 transacciones de ejemplo

---

### PASO 3 — Obtener credenciales de Supabase

1. En tu proyecto Supabase → **Settings** (⚙️) → **API**
2. Copia:
   - **Project URL** → algo como `https://abcdefgh.supabase.co`
   - **anon public key** → empieza con `eyJhbGciOiJIUzI1NiIs...`

---

### PASO 4 — Configurar el entorno local

```bash
# Clona o crea la carpeta del proyecto
mkdir bancodigital && cd bancodigital

# Copia los archivos: app.py, requirements.txt, supabase_schema.sql

# Crea el archivo .env con tus credenciales
cp .env.example .env
# Edita .env y pega tu URL y KEY de Supabase
```

Contenido de `.env`:
```env
SUPABASE_URL=https://TU_ID.supabase.co
SUPABASE_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

---

### PASO 5 — Instalar dependencias y ejecutar

```bash
# Crear entorno virtual (recomendado)
python -m venv venv
source venv/bin/activate        # Linux/Mac
venv\Scripts\activate           # Windows

# Instalar dependencias
pip install -r requirements.txt

# Ejecutar la app
streamlit run app.py
```

La app se abre automáticamente en http://localhost:8501

---

## 🌐 Deploy en Streamlit Cloud (opcional, gratis)

1. Sube tu código a GitHub (sin el `.env`)
2. Ve a https://streamlit.io/cloud → **New app**
3. Conecta tu repositorio
4. En **Advanced settings → Secrets**, agrega:
   ```toml
   SUPABASE_URL = "https://tu_id.supabase.co"
   SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIs..."
   ```
5. Clic en **Deploy** → en ~2 minutos tendrás una URL pública

---

## 🎯 Funcionalidades

| Módulo | Descripción |
|--------|-------------|
| 📋 Transacciones | Listado con filtros por cliente, tipo, estado y fecha |
| 📊 Análisis | Gráficas: volumen diario, donut por tipo, ingresos vs egresos, estados |
| 🏦 Cuentas | Cards con saldo, tipo y estado de cada cuenta |
| ➕ Nueva Transacción | Formulario para registrar operaciones y actualizar saldos en tiempo real |
| ⬇️ Exportar CSV | Descarga los datos filtrados |

---

## ⚡ Tips

- Los datos se cachean 30 segundos para evitar demasiadas llamadas a Supabase
- El botón **Actualizar datos** en el sidebar limpia el caché manualmente
- Para producción, habilita **Row Level Security (RLS)** en Supabase (líneas comentadas en el SQL)
- La vista `vista_transacciones` ya hace los JOINs necesarios; es la fuente principal de la app
