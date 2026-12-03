import sqlite3
from datetime import datetime, timedelta

import pandas as pd
import plotly.express as px
import streamlit as st

DB_PATH = "inventario.db"

st.set_page_config(
    page_title="StockFlow | Gestión de Inventario y Ventas",
    page_icon=":material/inventory_2:",
    layout="wide",
)


# =========================================================
# BASE DE DATOS (SQLite)
# =========================================================

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS productos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                codigo TEXT UNIQUE NOT NULL,
                nombre TEXT NOT NULL,
                categoria TEXT NOT NULL,
                stock INTEGER NOT NULL DEFAULT 0,
                stock_minimo INTEGER NOT NULL DEFAULT 5,
                precio_compra REAL NOT NULL,
                precio_venta REAL NOT NULL,
                creado_en TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS movimientos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                producto_id INTEGER NOT NULL,
                tipo TEXT NOT NULL,
                cantidad INTEGER NOT NULL,
                total REAL NOT NULL,
                nota TEXT,
                fecha TEXT NOT NULL,
                FOREIGN KEY (producto_id) REFERENCES productos(id)
            )
            """
        )

        # Datos de demostración solo la primera vez
        existe = conn.execute("SELECT COUNT(*) FROM productos").fetchone()[0]
        if existe == 0:
            hoy = datetime.now()
            demo_productos = [
                ("TEC-001", "Teclado Mecánico RGB", "Periféricos", 18, 6, 120.0, 189.0, hoy.strftime("%Y-%m-%d")),
                ("MOU-002", "Mouse Inalámbrico Pro", "Periféricos", 4, 8, 65.0, 110.0, hoy.strftime("%Y-%m-%d")),
                ("MON-003", "Monitor 24'' IPS 100Hz", "Monitores", 9, 4, 420.0, 590.0, hoy.strftime("%Y-%m-%d")),
                ("AUD-004", "Audífonos Studio USB", "Audio", 3, 5, 85.0, 145.0, hoy.strftime("%Y-%m-%d")),
                ("CAB-005", "Cable HDMI 2.1 2m", "Accesorios", 42, 10, 14.0, 28.0, hoy.strftime("%Y-%m-%d")),
                ("SSD-006", "SSD NVMe 1TB", "Almacenamiento", 12, 5, 195.0, 290.0, hoy.strftime("%Y-%m-%d")),
            ]
            conn.executemany(
                """
                INSERT INTO productos(codigo, nombre, categoria, stock, stock_minimo, precio_compra, precio_venta, creado_en)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                demo_productos,
            )

            demo_movs = [
                (1, "VENTA", 3, 567.0, "Venta mostrador", (hoy - timedelta(days=4)).strftime("%Y-%m-%d %H:%M")),
                (2, "VENTA", 5, 550.0, "Pedido oficina", (hoy - timedelta(days=3)).strftime("%Y-%m-%d %H:%M")),
                (3, "VENTA", 2, 1180.0, "Cliente corporativo", (hoy - timedelta(days=2)).strftime("%Y-%m-%d %H:%M")),
                (5, "REPOSICION", 20, 280.0, "Ingreso proveedor", (hoy - timedelta(days=1)).strftime("%Y-%m-%d %H:%M")),
                (6, "VENTA", 4, 1160.0, "Venta web", hoy.strftime("%Y-%m-%d %H:%M")),
            ]
            conn.executemany(
                """
                INSERT INTO movimientos(producto_id, tipo, cantidad, total, nota, fecha)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                demo_movs,
            )


def leer_productos() -> pd.DataFrame:
    with get_conn() as conn:
        return pd.read_sql_query("SELECT * FROM productos ORDER BY id DESC", conn)


def leer_movimientos() -> pd.DataFrame:
    with get_conn() as conn:
        return pd.read_sql_query(
            """
            SELECT m.id, m.fecha, p.codigo, p.nombre AS producto, p.categoria,
                   m.tipo, m.cantidad, m.total, m.nota
            FROM movimientos m
            JOIN productos p ON p.id = m.producto_id
            ORDER BY m.id DESC
            """,
            conn,
        )


def registrar_movimiento(producto_id: int, tipo: str, cantidad: int, nota: str):
    with get_conn() as conn:
        prod = conn.execute("SELECT * FROM productos WHERE id = ?", (producto_id,)).fetchone()
        if not prod:
            return False, "Producto no encontrado."

        if tipo == "VENTA":
            if cantidad > prod["stock"]:
                return False, f"Stock insuficiente. Disponible: {prod['stock']}."
            nuevo_stock = prod["stock"] - cantidad
            total = round(cantidad * prod["precio_venta"], 2)
        else:
            nuevo_stock = prod["stock"] + cantidad
            total = round(cantidad * prod["precio_compra"], 2)

        conn.execute("UPDATE productos SET stock = ? WHERE id = ?", (nuevo_stock, producto_id))
        conn.execute(
            """
            INSERT INTO movimientos(producto_id, tipo, cantidad, total, nota, fecha)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (producto_id, tipo, cantidad, total, nota.strip(), datetime.now().strftime("%Y-%m-%d %H:%M")),
        )
    return True, f"{tipo.capitalize()} registrada correctamente (nuevo stock: {nuevo_stock})."


def crear_producto(codigo: str, nombre: str, categoria: str, stock: int, stock_min: int, p_compra: float, p_venta: float):
    try:
        with get_conn() as conn:
            conn.execute(
                """
                INSERT INTO productos(codigo, nombre, categoria, stock, stock_minimo, precio_compra, precio_venta, creado_en)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    codigo.strip().upper(),
                    nombre.strip(),
                    categoria.strip(),
                    stock,
                    stock_min,
                    p_compra,
                    p_venta,
                    datetime.now().strftime("%Y-%m-%d"),
                ),
            )
        return True, f"Producto '{nombre}' registrado."
    except sqlite3.IntegrityError:
        return False, f"Ya existe un producto con el código '{codigo.upper()}'."


def actualizar_producto(producto_id: int, stock_min: int, p_compra: float, p_venta: float):
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE productos
            SET stock_minimo = ?, precio_compra = ?, precio_venta = ?
            WHERE id = ?
            """,
            (stock_min, p_compra, p_venta, producto_id),
        )
    return True, "Producto actualizado."


def eliminar_producto(producto_id: int):
    with get_conn() as conn:
        conn.execute("DELETE FROM movimientos WHERE producto_id = ?", (producto_id,))
        conn.execute("DELETE FROM productos WHERE id = ?", (producto_id,))
    return True, "Producto eliminado."


# =========================================================
# INTERFAZ DE USUARIO (Streamlit puro)
# =========================================================

def tab_dashboard(df_prod: pd.DataFrame, df_mov: pd.DataFrame):
    valor_inventario = float((df_prod["stock"] * df_prod["precio_compra"]).sum()) if not df_prod.empty else 0.0
    total_ventas = float(df_mov[df_mov["tipo"] == "VENTA"]["total"].sum()) if not df_mov.empty else 0.0
    bajo_stock = df_prod[df_prod["stock"] <= df_prod["stock_minimo"]] if not df_prod.empty else pd.DataFrame()

    with st.container(border=True):
        st.subheader("Indicadores principales", divider="gray")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Productos activos", len(df_prod))
        c2.metric("Unidades en stock", int(df_prod["stock"].sum()) if not df_prod.empty else 0)
        c3.metric("Valor en almacén", f"S/ {valor_inventario:,.2f}")
        c4.metric("Ingresos por ventas", f"S/ {total_ventas:,.2f}")

    if not bajo_stock.empty:
        with st.container(border=True):
            st.subheader("Alertas de stock bajo", divider="gray")
            st.warning(
                f"Hay {len(bajo_stock)} producto(s) por debajo o igual al stock mínimo.",
                icon=":material/warning:",
            )
            st.dataframe(
                bajo_stock[["codigo", "nombre", "categoria", "stock", "stock_minimo"]],
                width="stretch",
                hide_index=True,
            )

    col_izq, col_der = st.columns(2)
    with col_izq:
        with st.container(border=True):
            st.subheader("Stock por categoría", divider="gray")
            if not df_prod.empty:
                por_cat = df_prod.groupby("categoria", as_index=False)["stock"].sum()
                fig = px.bar(
                    por_cat,
                    x="categoria",
                    y="stock",
                    color="categoria",
                    text_auto=True,
                )
                fig.update_layout(
                    showlegend=False,
                    margin=dict(t=10, b=10, l=0, r=0),
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                )
                st.plotly_chart(fig, width="stretch")
            else:
                st.info("Sin productos para graficar.", icon=":material/info:")

    with col_der:
        with st.container(border=True):
            st.subheader("Ventas recientes por producto", divider="gray")
            df_ventas = df_mov[df_mov["tipo"] == "VENTA"] if not df_mov.empty else pd.DataFrame()
            if not df_ventas.empty:
                por_prod = df_ventas.groupby("producto", as_index=False)["total"].sum()
                fig2 = px.pie(por_prod, names="producto", values="total", hole=0.55)
                fig2.update_layout(
                    margin=dict(t=10, b=10, l=0, r=0),
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                )
                st.plotly_chart(fig2, width="stretch")
            else:
                st.info("Aún no hay ventas registradas.", icon=":material/info:")


def tab_operaciones(df_prod: pd.DataFrame):
    if df_prod.empty:
        st.info("Primero registra productos en la pestaña Inventario.", icon=":material/info:")
        return

    opciones = {
        f"{r['codigo']} — {r['nombre']} (Stock: {r['stock']} | Venta: S/ {r['precio_venta']:.2f})": int(r["id"])
        for _, r in df_prod.iterrows()
    }

    with st.form("form_operacion", border=True):
        st.subheader("Registrar venta o reposición", divider="gray")
        col1, col2 = st.columns([2, 1])
        with col1:
            sel = st.selectbox("Producto *", list(opciones.keys()))
        with col2:
            tipo = st.selectbox("Tipo de movimiento *", ["VENTA", "REPOSICION"])

        col3, col4 = st.columns([1, 2])
        with col3:
            cantidad = st.number_input("Cantidad *", min_value=1, step=1, value=1)
        with col4:
            nota = st.text_input("Nota / Referencia", placeholder="Ej: Boleta #104 o Ingreso proveedor")

        enviar = st.form_submit_button(
            "Confirmar movimiento",
            type="primary",
            icon=":material/check_circle:",
            width="stretch",
        )

    if enviar:
        ok, msg = registrar_movimiento(opciones[sel], tipo, int(cantidad), nota)
        if ok:
            st.success(msg, icon=":material/check_circle:")
            st.rerun()
        else:
            st.error(msg, icon=":material/error:")


def tab_inventario(df_prod: pd.DataFrame):
    with st.container(border=True):
        st.subheader("Catálogo de productos", divider="gray")
        c1, c2 = st.columns([2, 1])
        with c1:
            busqueda = st.text_input("Buscar por código o nombre", placeholder="Ej: TEC-001 o Monitor")
        with c2:
            cats = ["Todas"] + sorted(df_prod["categoria"].unique().tolist()) if not df_prod.empty else ["Todas"]
            cat_sel = st.selectbox("Categoría", cats)

        df_vista = df_prod.copy()
        if cat_sel != "Todas":
            df_vista = df_vista[df_vista["categoria"] == cat_sel]
        if busqueda:
            mask = (
                df_vista["codigo"].str.contains(busqueda, case=False, na=False)
                | df_vista["nombre"].str.contains(busqueda, case=False, na=False)
            )
            df_vista = df_vista[mask]

        st.dataframe(
            df_vista[["codigo", "nombre", "categoria", "stock", "stock_minimo", "precio_compra", "precio_venta"]],
            width="stretch",
            hide_index=True,
            column_config={
                "precio_compra": st.column_config.NumberColumn("P. Compra", format="S/ %.2f"),
                "precio_venta": st.column_config.NumberColumn("P. Venta", format="S/ %.2f"),
            },
        )

    col_nuevo, col_editar = st.columns(2)

    with col_nuevo:
        with st.form("form_nuevo_producto", border=True):
            st.subheader("Nuevo producto", divider="gray")
            codigo = st.text_input("Código *", placeholder="Ej: LAP-007")
            nombre = st.text_input("Nombre *", placeholder="Ej: Laptop 15''")
            categoria = st.selectbox("Categoría *", ["Periféricos", "Monitores", "Audio", "Almacenamiento", "Accesorios"])

            c_a, c_b = st.columns(2)
            stock = c_a.number_input("Stock inicial", min_value=0, step=1, value=10)
            stock_min = c_b.number_input("Stock mínimo", min_value=1, step=1, value=5)

            c_c, c_d = st.columns(2)
            p_compra = c_c.number_input("Precio compra", min_value=0.1, step=1.0, value=50.0)
            p_venta = c_d.number_input("Precio venta", min_value=0.1, step=1.0, value=80.0)

            crear = st.form_submit_button("Guardar producto", type="primary", icon=":material/save:", width="stretch")

        if crear:
            if not codigo.strip() or not nombre.strip():
                st.error("Código y nombre son obligatorios.", icon=":material/error:")
            elif p_venta < p_compra:
                st.error("El precio de venta no debe ser menor al de compra.", icon=":material/error:")
            else:
                ok, msg = crear_producto(codigo, nombre, categoria, int(stock), int(stock_min), float(p_compra), float(p_venta))
                if ok:
                    st.success(msg, icon=":material/check_circle:")
                    st.rerun()
                else:
                    st.error(msg, icon=":material/error:")

    with col_editar:
        with st.container(border=True):
            st.subheader("Editar o eliminar producto", divider="gray")
            if df_prod.empty:
                st.info("No hay productos.", icon=":material/info:")
                return

            mapa = {f"{r['codigo']} — {r['nombre']}": r for _, r in df_prod.iterrows()}
            sel_edit = st.selectbox("Selecciona producto", list(mapa.keys()))
            prod = mapa[sel_edit]

            with st.form("form_editar_prod", border=False):
                n_min = st.number_input("Nuevo stock mínimo", min_value=1, value=int(prod["stock_minimo"]))
                n_comp = st.number_input("Nuevo precio compra", min_value=0.1, value=float(prod["precio_compra"]))
                n_vent = st.number_input("Nuevo precio venta", min_value=0.1, value=float(prod["precio_venta"]))
                guardar = st.form_submit_button("Actualizar precios/mínimo", icon=":material/edit:", width="stretch")

            if guardar:
                ok, msg = actualizar_producto(int(prod["id"]), int(n_min), float(n_comp), float(n_vent))
                if ok:
                    st.success(msg, icon=":material/check_circle:")
                    st.rerun()

            if st.button("Eliminar producto", icon=":material/delete:", width="stretch"):
                ok, msg = eliminar_producto(int(prod["id"]))
                if ok:
                    st.success(msg, icon=":material/check_circle:")
                    st.rerun()


def tab_historial(df_mov: pd.DataFrame):
    with st.container(border=True):
        st.subheader("Historial de movimientos", divider="gray")
        if df_mov.empty:
            st.info("No hay movimientos registrados.", icon=":material/info:")
            return

        tipo_filtro = st.segmented_control(
            "Filtrar por tipo",
            ["Todos", "VENTA", "REPOSICION"],
            default="Todos",
        )
        df_show = df_mov if not tipo_filtro or tipo_filtro == "Todos" else df_mov[df_mov["tipo"] == tipo_filtro]

        st.dataframe(
            df_show,
            width="stretch",
            hide_index=True,
            column_config={
                "total": st.column_config.NumberColumn("Total", format="S/ %.2f"),
            },
        )

        csv = df_show.to_csv(index=False).encode("utf-8")
        st.download_button(
            "Descargar historial (CSV)",
            data=csv,
            file_name=f"movimientos_{datetime.now().strftime('%Y%m%d')}.csv",
            mime="text/csv",
            icon=":material/download:",
            type="primary",
            width="stretch",
        )


def main():
    init_db()
    st.title("StockFlow — Inventario y Ventas", icon=":material/inventory_2:")
    st.caption("Control de almacén, punto de venta rápido, alertas de reposición y analítica en tiempo real.")

    df_prod = leer_productos()
    df_mov = leer_movimientos()

    t1, t2, t3, t4 = st.tabs([
        ":material/dashboard: Dashboard",
        ":material/point_of_sale: Ventas / Entradas",
        ":material/inventory_2: Inventario",
        ":material/history: Historial",
    ])

    with t1:
        tab_dashboard(df_prod, df_mov)
    with t2:
        tab_operaciones(df_prod)
    with t3:
        tab_inventario(df_prod)
    with t4:
        tab_historial(df_mov)


if __name__ == "__main__":
    main()
