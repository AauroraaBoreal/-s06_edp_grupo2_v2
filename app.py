import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from supabase import create_client, Client
from datetime import datetime, timedelta
import os
from dotenv import load_dotenv

load_dotenv()

# ── Configuración de página ──────────────────────────────────────────────────
st.set_page_config(
    page_title="BancoDigital · Transacciones",
    page_icon="💳",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── CSS personalizado ─────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@300;400;500;600&family=DM+Mono&display=swap');

html, body, [class*="css"] {
    font-family: 'DM Sans', sans-serif;
}

/* Sidebar */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0f172a 0%, #1e293b 100%);
}
[data-testid="stSidebar"] * { color: #e2e8f0 !important; }
[data-testid="stSidebar"] .stSelectbox label,
[data-testid="stSidebar"] .stDateInput label { color: #94a3b8 !important; font-size: 0.8rem; }

/* Métricas */
[data-testid="metric-container"] {
    background: white;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    padding: 16px 20px;
    box-shadow: 0 1px 3px rgba(0,0,0,.06);
}
[data-testid="metric-container"] [data-testid="stMetricLabel"] {
    font-size: 0.75rem;
    color: #64748b;
    font-weight: 500;
    text-transform: uppercase;
    letter-spacing: .05em;
}
[data-testid="metric-container"] [data-testid="stMetricValue"] {
    font-size: 1.6rem;
    font-weight: 600;
    color: #0f172a;
}

/* Dataframe */
[data-testid="stDataFrame"] { border-radius: 10px; overflow: hidden; }

/* Tabs */
.stTabs [data-baseweb="tab-list"] { gap: 8px; }
.stTabs [data-baseweb="tab"] {
    border-radius: 8px 8px 0 0;
    font-weight: 500;
    color: #64748b;
}
.stTabs [aria-selected="true"] { color: #3b82f6 !important; }

/* Botones */
.stButton button {
    border-radius: 8px;
    font-weight: 500;
    background: #3b82f6;
    color: white;
    border: none;
}
.stButton button:hover { background: #2563eb; }

/* Header */
.page-header {
    background: linear-gradient(135deg, #0f172a 0%, #1e3a5f 100%);
    color: white;
    padding: 28px 32px;
    border-radius: 16px;
    margin-bottom: 24px;
}
.page-header h1 { margin: 0; font-size: 1.8rem; font-weight: 600; }
.page-header p  { margin: 4px 0 0; color: #94a3b8; font-size: 0.9rem; }

/* Badges de estado */
.badge {
    display: inline-block;
    padding: 2px 10px;
    border-radius: 99px;
    font-size: 0.75rem;
    font-weight: 500;
}
.badge-completada  { background:#dcfce7; color:#16a34a; }
.badge-pendiente   { background:#fef9c3; color:#ca8a04; }
.badge-fallida     { background:#fee2e2; color:#dc2626; }
.badge-cancelada   { background:#f1f5f9; color:#64748b; }
</style>
""", unsafe_allow_html=True)


# ── Conexión Supabase ─────────────────────────────────────────────────────────
@st.cache_resource(show_spinner=False)
def get_supabase() -> Client:
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")
    if not url or not key:
        st.error("⚠️ Configura SUPABASE_URL y SUPABASE_KEY en el archivo .env")
        st.stop()
    client = create_client(url, key)
    # Apuntar al schema "ml" en todas las llamadas a la API REST
    client.schema("ml")
    return client

supabase = get_supabase()


# ── Funciones de datos ────────────────────────────────────────────────────────
@st.cache_data(ttl=30, show_spinner=False)
def load_clientes():
    res = supabase.table("clientes").select("id, nombre, email").order("nombre").execute()
    return pd.DataFrame(res.data)

@st.cache_data(ttl=30, show_spinner=False)
def load_cuentas(cliente_id=None):
    q = supabase.table("cuentas").select(
        "id, numero_cuenta, tipo, saldo, moneda, estado, cliente_id, clientes(nombre)"
    )
    if cliente_id:
        q = q.eq("cliente_id", cliente_id)
    return pd.DataFrame(q.execute().data)

@st.cache_data(ttl=30, show_spinner=False)
def load_transacciones(cuenta_id=None, tipo=None, estado=None, fecha_ini=None, fecha_fin=None):
    q = supabase.table("vista_transacciones").select("*")
    if cuenta_id:
        q = q.or_(f"cuenta_origen.eq.{cuenta_id},cuenta_destino.eq.{cuenta_id}")
    if tipo and tipo != "Todos":
        q = q.eq("tipo", tipo)
    if estado and estado != "Todos":
        q = q.eq("estado", estado)
    if fecha_ini:
        q = q.gte("created_at", fecha_ini.isoformat())
    if fecha_fin:
        q = q.lte("created_at", (fecha_fin + timedelta(days=1)).isoformat())
    q = q.order("created_at", desc=True).limit(500)
    df = pd.DataFrame(q.execute().data)
    if not df.empty:
        df["created_at"] = pd.to_datetime(df["created_at"])
        df["fecha"] = df["created_at"].dt.date
    return df

def nueva_transaccion(origen_id, destino_id, tipo, monto, descripcion):
    payload = {
        "cuenta_origen_id": origen_id,
        "cuenta_destino_id": destino_id if destino_id else None,
        "tipo": tipo,
        "monto": float(monto),
        "descripcion": descripcion,
        "estado": "completada",
    }
    supabase.table("transacciones").insert(payload).execute()
    # Actualizar saldos
    if tipo in ("retiro", "transferencia", "pago_servicio", "compra"):
        cta = supabase.table("cuentas").select("saldo").eq("id", origen_id).single().execute().data
        nuevo_saldo = float(cta["saldo"]) - float(monto)
        supabase.table("cuentas").update({"saldo": nuevo_saldo}).eq("id", origen_id).execute()
    if tipo in ("deposito", "reembolso"):
        cta = supabase.table("cuentas").select("saldo").eq("id", origen_id).single().execute().data
        nuevo_saldo = float(cta["saldo"]) + float(monto)
        supabase.table("cuentas").update({"saldo": nuevo_saldo}).eq("id", origen_id).execute()
    if tipo == "transferencia" and destino_id:
        cta = supabase.table("cuentas").select("saldo").eq("id", destino_id).single().execute().data
        nuevo_saldo = float(cta["saldo"]) + float(monto)
        supabase.table("cuentas").update({"saldo": nuevo_saldo}).eq("id", destino_id).execute()
    st.cache_data.clear()


# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 💳 BancoDigital")
    st.markdown("---")
    st.markdown("### 🔍 Filtros")

    clientes_df = load_clientes()
    opciones_clientes = {"Todos los clientes": None}
    opciones_clientes.update({r["nombre"]: r["id"] for _, r in clientes_df.iterrows()})
    cliente_sel = st.selectbox("Cliente", list(opciones_clientes.keys()))
    cliente_id  = opciones_clientes[cliente_sel]

    tipo_sel   = st.selectbox("Tipo", ["Todos","deposito","retiro","transferencia","pago_servicio","compra","reembolso"])
    estado_sel = st.selectbox("Estado", ["Todos","completada","pendiente","fallida","cancelada"])

    col1, col2 = st.columns(2)
    fecha_ini  = col1.date_input("Desde", datetime.now() - timedelta(days=60))
    fecha_fin  = col2.date_input("Hasta", datetime.now())

    st.markdown("---")
    if st.button("🔄 Actualizar datos"):
        st.cache_data.clear()
        st.rerun()


# ── Carga de datos ────────────────────────────────────────────────────────────
cuentas_df     = load_cuentas(cliente_id)
transacciones_df = load_transacciones(None, tipo_sel, estado_sel, fecha_ini, fecha_fin)

# Filtrar transacciones por cuentas del cliente seleccionado
if cliente_id and not cuentas_df.empty:
    numeros = set(cuentas_df["numero_cuenta"])
    transacciones_df = transacciones_df[
        transacciones_df["cuenta_origen"].isin(numeros) |
        transacciones_df["cuenta_destino"].isin(numeros)
    ]


# ── Header ────────────────────────────────────────────────────────────────────
nombre_cliente = cliente_sel if cliente_sel != "Todos los clientes" else "Todos los clientes"
st.markdown(f"""
<div class="page-header">
    <h1>💳 Panel de Transacciones</h1>
    <p>BancoDigital · {nombre_cliente} · {datetime.now().strftime('%d %b %Y, %H:%M')}</p>
</div>
""", unsafe_allow_html=True)


# ── Métricas ──────────────────────────────────────────────────────────────────
col1, col2, col3, col4, col5 = st.columns(5)

saldo_total    = cuentas_df["saldo"].sum() if not cuentas_df.empty else 0
total_tx       = len(transacciones_df)
ingresos       = transacciones_df[transacciones_df["tipo"].isin(["deposito","reembolso"])]["monto"].sum() if not transacciones_df.empty else 0
egresos        = transacciones_df[transacciones_df["tipo"].isin(["retiro","compra","pago_servicio"])]["monto"].sum() if not transacciones_df.empty else 0
pendientes     = len(transacciones_df[transacciones_df["estado"] == "pendiente"]) if not transacciones_df.empty else 0

col1.metric("💰 Saldo Total", f"S/ {saldo_total:,.2f}")
col2.metric("📊 Transacciones", f"{total_tx:,}")
col3.metric("📈 Ingresos", f"S/ {ingresos:,.2f}")
col4.metric("📉 Egresos",  f"S/ {egresos:,.2f}")
col5.metric("⏳ Pendientes", pendientes)


# ── Tabs ──────────────────────────────────────────────────────────────────────
tab1, tab2, tab3, tab4 = st.tabs(["📋 Transacciones", "📊 Análisis", "🏦 Cuentas", "➕ Nueva Transacción"])


# ── TAB 1: LISTADO ────────────────────────────────────────────────────────────
with tab1:
    st.markdown(f"**{len(transacciones_df)} registros encontrados**")

    if transacciones_df.empty:
        st.info("No hay transacciones con los filtros aplicados.")
    else:
        df_display = transacciones_df[[
            "created_at","tipo","monto","moneda","descripcion",
            "estado","cuenta_origen","cuenta_destino","cliente_origen"
        ]].copy()
        df_display.columns = ["Fecha","Tipo","Monto","Moneda","Descripción","Estado","Cta. Origen","Cta. Destino","Cliente"]
        df_display["Fecha"]  = df_display["Fecha"].dt.strftime("%d/%m/%Y %H:%M")
        df_display["Monto"]  = df_display["Monto"].apply(lambda x: f"{x:,.2f}")

        # Colores por tipo
        tipo_color = {
            "deposito":"🟢","retiro":"🔴","transferencia":"🔵",
            "pago_servicio":"🟡","compra":"🟠","reembolso":"🟣"
        }
        df_display["Tipo"] = df_display["Tipo"].map(lambda t: f"{tipo_color.get(t,'⚪')} {t}")

        st.dataframe(df_display, use_container_width=True, height=420)

        # Descarga CSV
        csv = df_display.to_csv(index=False).encode("utf-8")
        st.download_button("⬇️ Exportar CSV", csv, "transacciones.csv", "text/csv")


# ── TAB 2: ANÁLISIS ───────────────────────────────────────────────────────────
with tab2:
    if transacciones_df.empty:
        st.info("Sin datos para graficar.")
    else:
        col_g1, col_g2 = st.columns(2)

        # Gráfico de volumen diario
        with col_g1:
            daily = transacciones_df.groupby("fecha")["monto"].sum().reset_index()
            fig1 = px.bar(daily, x="fecha", y="monto",
                          title="Volumen diario (S/)",
                          color_discrete_sequence=["#3b82f6"])
            fig1.update_layout(margin=dict(t=40,b=20), height=300,
                               plot_bgcolor="white", paper_bgcolor="white")
            st.plotly_chart(fig1, use_container_width=True)

        # Donut por tipo
        with col_g2:
            by_tipo = transacciones_df.groupby("tipo")["monto"].sum().reset_index()
            fig2 = px.pie(by_tipo, names="tipo", values="monto",
                          title="Distribución por tipo",
                          hole=0.45,
                          color_discrete_sequence=px.colors.qualitative.Set3)
            fig2.update_layout(margin=dict(t=40,b=20), height=300,
                               paper_bgcolor="white")
            st.plotly_chart(fig2, use_container_width=True)

        col_g3, col_g4 = st.columns(2)

        # Ingresos vs Egresos por semana
        with col_g3:
            df_ie = transacciones_df.copy()
            df_ie["semana"] = df_ie["created_at"].dt.to_period("W").astype(str)
            df_ie["flujo"]  = df_ie["tipo"].apply(
                lambda t: "Ingreso" if t in ["deposito","reembolso"] else "Egreso"
            )
            weekly = df_ie.groupby(["semana","flujo"])["monto"].sum().reset_index()
            fig3 = px.bar(weekly, x="semana", y="monto", color="flujo",
                          title="Ingresos vs Egresos (semanal)",
                          barmode="group",
                          color_discrete_map={"Ingreso":"#22c55e","Egreso":"#ef4444"})
            fig3.update_layout(margin=dict(t=40,b=20), height=300,
                               plot_bgcolor="white", paper_bgcolor="white")
            st.plotly_chart(fig3, use_container_width=True)

        # Estado de transacciones
        with col_g4:
            by_estado = transacciones_df["estado"].value_counts().reset_index()
            by_estado.columns = ["estado","cantidad"]
            color_map = {"completada":"#22c55e","pendiente":"#eab308",
                         "fallida":"#ef4444","cancelada":"#94a3b8"}
            fig4 = px.bar(by_estado, x="estado", y="cantidad",
                          title="Transacciones por estado",
                          color="estado",
                          color_discrete_map=color_map)
            fig4.update_layout(margin=dict(t=40,b=20), height=300,
                               plot_bgcolor="white", paper_bgcolor="white",
                               showlegend=False)
            st.plotly_chart(fig4, use_container_width=True)

        # Monto promedio por tipo
        st.markdown("#### 📌 Estadísticas por tipo de transacción")
        stats = transacciones_df.groupby("tipo")["monto"].agg(
            Cantidad="count", Total="sum", Promedio="mean", Máximo="max"
        ).reset_index()
        stats["Total"]   = stats["Total"].apply(lambda x: f"S/ {x:,.2f}")
        stats["Promedio"]= stats["Promedio"].apply(lambda x: f"S/ {x:,.2f}")
        stats["Máximo"]  = stats["Máximo"].apply(lambda x: f"S/ {x:,.2f}")
        st.dataframe(stats, use_container_width=True, hide_index=True)


# ── TAB 3: CUENTAS ────────────────────────────────────────────────────────────
with tab3:
    if cuentas_df.empty:
        st.info("No hay cuentas disponibles.")
    else:
        st.markdown(f"**{len(cuentas_df)} cuentas activas**")

        # Cards de cuentas
        cols = st.columns(min(len(cuentas_df), 3))
        for i, (_, row) in enumerate(cuentas_df.iterrows()):
            color = {"ahorros":"#3b82f6","corriente":"#8b5cf6","plazo_fijo":"#f59e0b"}.get(row["tipo"],"#64748b")
            badge_color = {"activa":"#22c55e","inactiva":"#94a3b8","bloqueada":"#ef4444"}.get(row["estado"],"#94a3b8")
            nombre = row.get("clientes", {})
            nombre = nombre.get("nombre","—") if isinstance(nombre, dict) else "—"
            with cols[i % 3]:
                st.markdown(f"""
                <div style="border:1px solid #e2e8f0;border-radius:12px;padding:16px;
                            border-left:4px solid {color};background:white;margin-bottom:12px;">
                    <div style="font-size:.7rem;color:#64748b;text-transform:uppercase;letter-spacing:.05em;">{row['tipo']}</div>
                    <div style="font-size:1.1rem;font-weight:600;color:#0f172a;margin:4px 0;">{row['numero_cuenta']}</div>
                    <div style="font-size:.85rem;color:#475569;">{nombre}</div>
                    <div style="font-size:1.4rem;font-weight:700;color:{color};margin:8px 0;">
                        {row['moneda']} {float(row['saldo']):,.2f}
                    </div>
                    <span style="background:{badge_color}22;color:{badge_color};
                                 border-radius:99px;padding:2px 10px;font-size:.72rem;font-weight:500;">
                        {row['estado']}
                    </span>
                </div>
                """, unsafe_allow_html=True)


# ── TAB 4: NUEVA TRANSACCIÓN ──────────────────────────────────────────────────
with tab4:
    st.markdown("### Registrar nueva transacción")

    with st.form("form_nueva_tx", clear_on_submit=True):
        c1, c2 = st.columns(2)
        tipo_nueva = c1.selectbox("Tipo de transacción",
            ["deposito","retiro","transferencia","pago_servicio","compra","reembolso"])
        monto_nueva = c2.number_input("Monto (S/)", min_value=0.01, step=0.01, format="%.2f")

        # Cuenta origen
        cuentas_todas = load_cuentas()
        opciones_cta = {f"{r['numero_cuenta']} — {r.get('clientes',{}).get('nombre','?') if isinstance(r.get('clientes'), dict) else '?'}": r["id"]
                        for _, r in cuentas_todas.iterrows()}
        cta_origen_label = st.selectbox("Cuenta origen", list(opciones_cta.keys()))
        cta_origen_id    = opciones_cta[cta_origen_label]

        # Cuenta destino (solo para transferencias)
        cta_destino_id = None
        if tipo_nueva == "transferencia":
            destinos = {k: v for k, v in opciones_cta.items() if v != cta_origen_id}
            if destinos:
                cta_destino_label = st.selectbox("Cuenta destino", list(destinos.keys()))
                cta_destino_id    = destinos[cta_destino_label]

        descripcion_nueva = st.text_input("Descripción", placeholder="Ej: Pago de servicios")

        submitted = st.form_submit_button("✅ Registrar transacción", use_container_width=True)

        if submitted:
            if monto_nueva <= 0:
                st.error("El monto debe ser mayor a 0.")
            elif not descripcion_nueva.strip():
                st.error("Ingresa una descripción.")
            else:
                try:
                    nueva_transaccion(cta_origen_id, cta_destino_id, tipo_nueva, monto_nueva, descripcion_nueva)
                    st.success(f"✅ Transacción de S/ {monto_nueva:,.2f} registrada correctamente.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Error al registrar: {e}")
