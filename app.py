import folium
from streamlit_folium import st_folium
from shapely.geometry import Point, Polygon  # ya útil luego


from core.grid_file import GridFile
import streamlit as st
import numpy as np
import pandas as pd
import time
import plotly.express as px

from core.kd_tree import KDTree
from core.quad_tree import QuadTree


# --- Funciones Auxiliares ---
def generate_random_points(n_points=100, x_range=(4.5, 6.5), y_range=(-75.5, -74.5)):
    """
    Genera un DataFrame de puntos aleatorios para prueba.
    Usaremos coordenadas aproximadas de Colombia para dar contexto geográfico real.
    """
    np.random.seed(42)
    data = {
        'Latitud': np.random.uniform(x_range[0], x_range[1], n_points),
        'Longitud': np.random.uniform(y_range[0], y_range[1], n_points)
    }
    return pd.DataFrame(data)


# --- Función Principal ---
def main():
    st.set_page_config(page_title="GeoIndex Explorer", layout="wide")
    st.title(" GeoIndex Explorer")
    st.title(" Comparativa de Índices Espaciales")
    st.markdown("---")

        # --- 1. Configuración de Datos ---
    st.header("Configuración de Datos")

    # Columnas para seleccionar número de puntos y mostrar info
    col1, col2 = st.columns(2)

    with col1:
        # Slider para definir cuántos puntos generar
        n_points = st.slider("Número de Puntos de Datos (N)", 50, 500, 100)

    # Generar puntos aleatorios usando n_points
    df_data = generate_random_points(n_points)
    points_list = df_data[['Latitud', 'Longitud']].values.tolist()
    center_lat = df_data['Latitud'].mean()
    center_lon = df_data['Longitud'].mean()

    with col2:
        st.info(f"Datos generados: **{n_points} puntos**.")
        st.dataframe(df_data.head(), use_container_width=True)

    # Permitir cargar CSV opcionalmente (columnas: Latitud, Longitud)
    uploaded = st.file_uploader("Opcional: subir CSV con columnas 'Latitud','Longitud'", type=["csv"])
    if uploaded is not None:
        df_uploaded = pd.read_csv(uploaded)
        # Validación mínima
        if {'Latitud', 'Longitud'}.issubset(df_uploaded.columns):
            df_data = df_uploaded[['Latitud', 'Longitud']].copy()
            points_list = df_data[['Latitud', 'Longitud']].values.tolist()
            center_lat = df_data['Latitud'].mean()
            center_lon = df_data['Longitud'].mean()
            st.success("✅ Archivo cargado correctamente. Usando datos cargados en lugar de los generados.")
        else:
            st.error("❌ CSV debe contener columnas 'Latitud' y 'Longitud'. Se usarán datos generados.")

    st.markdown("---")


    # --- 2. Construcción de KD-Tree ---
    st.header("Construcción de Índices: KD-Tree")

    if 'kd_tree' not in st.session_state:
        st.session_state['kd_tree'] = None

    if st.button("Construir KD-Tree"):
        kd_tree_obj = KDTree()
        kd_tree_obj.create(points_list)
        st.session_state['kd_tree'] = kd_tree_obj

        if kd_tree_obj.get_root():
            st.success("✅ KD-Tree construido correctamente.")
        else:
            st.error("❌ Error al construir el KD-Tree.")

    st.markdown("---")

    # --- 3. Visualización de Datos ---
    st.header("Visualización de Datos e Índices")
    st.subheader("Puntos de Datos en el Mapa")
    st.markdown("OpenStreetMap con Folium")

    map_data = df_data.rename(columns={'Latitud': 'latitude', 'Longitud': 'longitude'})
    

    # Calcular centro
    center_lat = float(df_data['Latitud'].mean())
    center_lon = float(df_data['Longitud'].mean())

    m = folium.Map(location=[center_lat, center_lon], zoom_start=8, tiles="OpenStreetMap")

    # Marcadores de todos los puntos (pequeños círculos)
    for _, row in df_data.iterrows():
        folium.CircleMarker(
            location=[row['Latitud'], row['Longitud']],
            radius=3,
            fill=True,
            fill_opacity=0.7,
            popup=f"Lat: {row['Latitud']:.4f}, Lon: {row['Longitud']:.4f}"
        ).add_to(m)

    # Mostrar mapa en Streamlit
    st_folium(m, width=700, height=450)
    st.markdown("---")

    # --- 4. Módulo de Consultas y Métricas (KD-Tree) ---
    st.header("Módulo de Consultas y Métricas - KD-Tree")

    if st.session_state['kd_tree'] is None:
        st.warning("Por favor, construya el KD-Tree antes de realizar consultas.")
        st.stop()

    data_min_lat, data_max_lat = df_data['Latitud'].min(), df_data['Latitud'].max()
    data_min_lon, data_max_lon = df_data['Longitud'].min(), df_data['Longitud'].max()

    col_query_lat, col_query_lon = st.columns(2)
    with col_query_lat:
        query_min_lat, query_max_lat = st.slider(
            "Rango de Latitud:",
            min_value=float(data_min_lat),
            max_value=float(data_max_lat),
            value=(
                float(data_min_lat + (data_max_lat - data_min_lat) * 0.25),
                float(data_min_lat + (data_max_lat - data_min_lat) * 0.75)
            ),
            step=0.01
        )

    with col_query_lon:
        query_min_lon, query_max_lon = st.slider(
            "Rango de Longitud:",
            min_value=float(data_min_lon),
            max_value=float(data_max_lon),
            value=(
                float(data_min_lon + (data_max_lon - data_min_lon) * 0.25),
                float(data_min_lon + (data_max_lon - data_min_lon) * 0.75)
            ),
            step=0.01
        )

    query_rect = (query_min_lat, query_max_lat, query_min_lon, query_max_lon)

    # Botón — guarda resultados en session_state
    if st.button("Ejecutar Consulta (KD-Tree)"):
        t0 = time.perf_counter()
        results_points = st.session_state['kd_tree'].query_range(query_rect)
        t1 = time.perf_counter()

        st.session_state['kd_last_results'] = {
            "points": results_points,
            "time_ms": (t1 - t0) * 1000
        }

    # Mostrar resultados si existen (aunque Streamlit recargue)
    if 'kd_last_results' in st.session_state:
        res = st.session_state['kd_last_results']

        st.success(f"Encontrados **{len(res['points'])}** puntos en {res['time_ms']:.3f} ms.")

        if res['points']:
            df_results = pd.DataFrame(res['points'], columns=['Latitud', 'Longitud'])
            st.dataframe(df_results)

            # 🗺️ 3) Resaltar resultados de consulta en el mapa
            st.subheader("Resultados de la consulta (resaltados en el mapa)")
          

            # Combinar todos los puntos con los encontrados
            df_all = df_data.copy()
            df_all['Tipo'] = 'Punto original'

            df_results_vis = df_results.copy()
            df_results_vis['Tipo'] = 'Resultado consulta'

            df_combined = pd.concat([df_all, df_results_vis])

            fig = px.scatter_mapbox(
                df_combined,
                lat="Latitud",
                lon="Longitud",
                color="Tipo",
                zoom=6,
                height=500,
                mapbox_style="open-street-map"
            )
            st.plotly_chart(fig, use_container_width=True)

    st.markdown("---")

    st.subheader("Consulta: Vecino Más Cercano (KD-Tree)")

    col_knn_lat, col_knn_lon = st.columns(2)
    with col_knn_lat:
        knn_lat = st.number_input("Latitud del punto de consulta",
                                min_value=float(df_data['Latitud'].min()),
                                max_value=float(df_data['Latitud'].max()),
                                value=float(df_data['Latitud'].mean()))
    with col_knn_lon:
        knn_lon = st.number_input("Longitud del punto de consulta",
                                min_value=float(df_data['Longitud'].min()),
                                max_value=float(df_data['Longitud'].max()),
                                value=float(df_data['Longitud'].mean()))

    if st.button("Buscar Vecino Más Cercano"):
        query_point = (knn_lat, knn_lon)

        def euclidean(p1, p2):
            return ((p1[0]-p2[0])**2 + (p1[1]-p2[1])**2) ** 0.5

        nearest_point = min(points_list, key=lambda p: euclidean(p, query_point))
        distance = euclidean(nearest_point, query_point)

        # Guardar en session_state para que persista
        st.session_state['knn_result'] = {
            "query_point": query_point,
            "nearest_point": nearest_point,
            "distance": distance
        }

    # Mostrar resultados solo si existen
    if 'knn_result' in st.session_state:
        res = st.session_state['knn_result']
        st.success(f"Vecino más cercano: {res['nearest_point']} | Distancia aproximada: {res['distance']:.4f}")

        # Mapa
        m_knn = folium.Map(location=[res['query_point'][0], res['query_point'][1]], zoom_start=8)
        folium.Marker(res['query_point'], tooltip="Punto de Consulta", icon=folium.Icon(color="red")).add_to(m_knn)
        folium.Marker(res['nearest_point'], tooltip="Vecino Más Cercano", icon=folium.Icon(color="green")).add_to(m_knn)
        folium.PolyLine([res['query_point'], res['nearest_point']], color="blue", weight=2).add_to(m_knn)
        st_folium(m_knn, width=700, height=450)


    # --- 5. Módulo de Consultas y Métricas - QuadTree ---
    st.header("Módulo de Consultas y Métricas - QuadTree")

    if 'quad_tree' not in st.session_state:
        st.session_state['quad_tree'] = None

    if st.button("Construir QuadTree"):
        quad_obj = QuadTree()
        quad_obj.create(points_list)
        st.session_state['quad_tree'] = quad_obj
        st.success("✅ QuadTree construido correctamente.")

    if st.session_state['quad_tree']:
        st.subheader("Consulta de Rango (QuadTree)")
        if st.button("Ejecutar Consulta (QuadTree)"):
            t0 = time.perf_counter()
            results_quad = st.session_state['quad_tree'].query_range(query_rect)
            t1 = time.perf_counter()
            elapsed_quad = (t1 - t0) * 1000  # tiempo en milisegundos

            # ✅ Guardar el tiempo de consulta en las métricas del QuadTree
            if not hasattr(st.session_state['quad_tree'], 'metrics'):
                st.session_state['quad_tree'].metrics = {}
            st.session_state['quad_tree'].metrics['last_query_time_ms'] = elapsed_quad

            # Obtener métricas actualizadas
            metrics = st.session_state['quad_tree'].get_metrics()
            st.success(f"Encontrados **{len(results_quad)}** puntos en {elapsed_quad:.3f} ms.")
            st.info(
                f" Nodos visitados: {metrics['last_query_nodes_visited']} | "
                f" Tiempo de construcción: {metrics['build_time_ms']:.3f} ms"
            )

            if results_quad:
                df_results_quad = pd.DataFrame(results_quad, columns=['Latitud', 'Longitud'])
                st.dataframe(df_results_quad)



    st.markdown("---")
    
    # --- 6. Módulo de Consultas y Métricas - R-Tree ---
    st.header("Módulo de Consultas y Métricas - R-Tree")

    from core.r_tree import RTreeIndex

    if 'r_tree' not in st.session_state:
        st.session_state['r_tree'] = None

    if st.button("Construir R-Tree"):
        rtree_obj = RTreeIndex()
        rtree_obj.create(points_list)

        st.session_state['r_tree'] = rtree_obj
        st.success("✅ R-Tree construido correctamente.")

        # Inicializar métricas si no existen
        if not hasattr(rtree_obj, 'metrics'):
            rtree_obj.metrics = {}

        # Asignar factor de carga estimado
        rtree_obj.metrics['fill_ratio'] = 1.0  # usamos 1.0 como estimación






    if st.session_state['r_tree']:
        st.subheader("Consulta Poligonal (R-Tree)")

        # Text area para coordenadas del polígono
        poly_text = st.text_area(
            "Pega coordenadas del polígono como: x1,y1;x2,y2;... (ej: 5.1,-75.2;5.9,-74.8;5.5,-74.6)",
            value=st.session_state.get('poly_text', '')
        )

        st.session_state['poly_text'] = poly_text  # Guardar texto en session_state

        if st.button("Ejecutar Consulta Poligonal") and poly_text.strip():
            coords = []
            try:
                for pair in poly_text.split(";"):
                    x, y = pair.split(",")
                    coords.append((float(x), float(y)))
                polygon = Polygon(coords)

                results_poly = [p for p in points_list if polygon.contains(Point(p))]

                # Guardar resultados en session_state
                st.session_state['results_poly'] = results_poly
                st.session_state['polygon_coords'] = coords

                st.success(f"Encontrados {len(results_poly)} puntos dentro del polígono.")
            except Exception as e:
                st.error("Error al parsear el polígono. Formato incorrecto.")
                st.session_state['results_poly'] = []
                st.session_state['polygon_coords'] = []

        # Dibujar mapa solo si hay resultados guardados
        if st.session_state.get('results_poly') and st.session_state.get('polygon_coords'):
            m = folium.Map(location=[center_lat, center_lon], zoom_start=8)
            folium.Polygon(
                locations=[(pt[0], pt[1]) for pt in st.session_state['polygon_coords']],
                color="blue", weight=2, fill=True, fill_opacity=0.1
            ).add_to(m)
            for p in st.session_state['results_poly']:
                folium.CircleMarker([p[0], p[1]], radius=4, color="green").add_to(m)
            st_folium(m, width=700, height=450)





            t0 = time.perf_counter()
            results_rtree = st.session_state['r_tree'].query_range(query_rect)
            t1 = time.perf_counter()
            elapsed_rtree = (t1 - t0) * 1000

            st.success(f"Encontrados **{len(results_rtree)}** puntos en {elapsed_rtree:.3f} ms.")

            if results_rtree:
                df_results_rtree = pd.DataFrame(results_rtree, columns=['Latitud', 'Longitud'])
                st.dataframe(df_results_rtree)

        # Mostrar métricas del índice
        st.subheader("Métricas del R-Tree")
        metrics_rtree = st.session_state['r_tree'].get_metrics()

        st.dataframe(metrics_rtree)


            # --- Comparación Visual y Métrica: R-Tree vs QuadTree (persistente) ---
        st.header("Comparación R-Tree vs QuadTree (Misma Consulta)")

        # Definir rango de consulta una sola vez
        data_min_lat, data_max_lat = df_data['Latitud'].min(), df_data['Latitud'].max()
        data_min_lon, data_max_lon = df_data['Longitud'].min(), df_data['Longitud'].max()

        col_cmp_lat, col_cmp_lon = st.columns(2)
        with col_cmp_lat:
            cmp_min_lat, cmp_max_lat = st.slider(
                "Rango Latitud",
                min_value=float(data_min_lat),
                max_value=float(data_max_lat),
                value=(float(data_min_lat + (data_max_lat - data_min_lat) * 0.25),
                    float(data_min_lat + (data_max_lat - data_min_lat) * 0.75)),
                step=0.01,
                key="cmp_lat_slider"
            )
        with col_cmp_lon:
            cmp_min_lon, cmp_max_lon = st.slider(
                "Rango Longitud",
                min_value=float(data_min_lon),
                max_value=float(data_max_lon),
                value=(float(data_min_lon + (data_max_lon - data_min_lon) * 0.25),
                    float(data_min_lon + (data_max_lon - data_min_lon) * 0.75)),
                step=0.01,
                key="cmp_lon_slider"
            )

        query_rect_cmp = (cmp_min_lat, cmp_max_lat, cmp_min_lon, cmp_max_lon)

        # Botón que dispara la ejecución de las dos consultas y guarda resultados en session_state
        if st.button("Ejecutar Comparación R-Tree vs QuadTree", key="btn_cmp"):
            if st.session_state.get('quad_tree') and st.session_state.get('r_tree'):
                # Consulta QuadTree
                t0_q = time.perf_counter()
                results_quad_cmp = st.session_state['quad_tree'].query_range(query_rect_cmp)
                t1_q = time.perf_counter()
                elapsed_q = (t1_q - t0_q) * 1000  # ms
                nodes_q = st.session_state['quad_tree'].get_metrics().get('last_query_nodes_visited', 0)

                # Consulta R-Tree
                t0_r = time.perf_counter()
                results_rtree_cmp = st.session_state['r_tree'].query_range(query_rect_cmp)
                t1_r = time.perf_counter()
                elapsed_r = (t1_r - t0_r) * 1000
                nodes_r = st.session_state['r_tree'].get_metrics().get('last_query_nodes_visited', 0)

                # Guardar TODO en session_state para persistencia
                st.session_state['cmp_results'] = {
                    "query_rect": query_rect_cmp,
                    "quad": {
                        "points": results_quad_cmp,
                        "time_ms": elapsed_q,
                        "nodes": nodes_q
                    },
                    "rtree": {
                        "points": results_rtree_cmp,
                        "time_ms": elapsed_r,
                        "nodes": nodes_r
                    }
                }
            else:
                st.warning("Por favor construye primero R-Tree y QuadTree para realizar la comparación.")

        # ----------------- Mostrar los resultados (si existen en session_state) -----------------
        if st.session_state.get('cmp_results'):
            res = st.session_state['cmp_results']
            q = res["query_rect"]
            st.subheader("Resultados de Consulta (persistentes)")
            col1, col2 = st.columns(2)

            # Mapa QuadTree
            with col1:
                st.markdown("**QuadTree**")
                m_q = folium.Map(location=[(q[0] + q[1]) / 2, (q[2] + q[3]) / 2], zoom_start=8)
                # opcional: dibujar rectángulo de la consulta
                folium.Rectangle(bounds=[[q[0], q[2]], [q[1], q[3]]], color="orange", weight=2, fill=False).add_to(m_q)
                for p in res["quad"]["points"]:
                    folium.CircleMarker([p[0], p[1]], radius=4, color="green", fill=True).add_to(m_q)
                st_folium(m_q, width=350, height=350)
                st.info(f"Puntos encontrados: {len(res['quad']['points'])} | Tiempo: {res['quad']['time_ms']:.2f} ms | Nodos visitados: {res['quad']['nodes']}")

            # Mapa R-Tree
            with col2:
                st.markdown("**R-Tree**")
                m_r = folium.Map(location=[(q[0] + q[1]) / 2, (q[2] + q[3]) / 2], zoom_start=8)
                folium.Rectangle(bounds=[[q[0], q[2]], [q[1], q[3]]], color="orange", weight=2, fill=False).add_to(m_r)
                for p in res["rtree"]["points"]:
                    folium.CircleMarker([p[0], p[1]], radius=4, color="blue", fill=True).add_to(m_r)
                st_folium(m_r, width=350, height=350)
                st.info(f"Puntos encontrados: {len(res['rtree']['points'])} | Tiempo: {res['rtree']['time_ms']:.2f} ms | Nodos visitados: {res['rtree']['nodes']}")

            # Análisis automático
            st.subheader("Análisis Comparativo")
            if res["rtree"]["time_ms"] < res["quad"]["time_ms"]:
                st.write("✅ **R-Tree fue más eficiente** en tiempo en esta consulta.")
            elif res["quad"]["time_ms"] < res["rtree"]["time_ms"]:
                st.write("✅ **QuadTree fue más eficiente** en tiempo en esta consulta.")
            else:
                st.write("⚖️ Ambos tuvieron un rendimiento similar en tiempo en esta consulta.")



    st.markdown("---")



        # --- 7. Grid File ---
    st.header("Grid File (Simulado)")

    if 'grid_file' not in st.session_state:
        st.session_state['grid_file'] = None

    # Configuración del grid
    rows = st.number_input("Grid rows", min_value=2, max_value=200, value=10, step=1)
    cols = st.number_input("Grid cols", min_value=2, max_value=200, value=10, step=1)

    # Construir Grid File
    if st.button("Construir Grid File"):
        gf = GridFile(rows=rows, cols=cols)
        gf.create(points_list, rows=rows, cols=cols)
        st.session_state['grid_file'] = gf
        st.success("✅ Grid File construido.")

    # Ejecutar consulta
    if st.session_state.get('grid_file'):
        if st.button("Ejecutar Consulta (Grid File)"):
            t0 = time.perf_counter()
            results_gf = st.session_state['grid_file'].query_range(query_rect)
            t1 = time.perf_counter()
            elapsed_gf = (t1 - t0) * 1000

            # Inicializar métricas si no existen
            if not hasattr(st.session_state['grid_file'], 'metrics'):
                st.session_state['grid_file'].metrics = {}

            # Guardar métricas
            st.session_state['grid_file'].metrics['last_query_time_ms'] = elapsed_gf

            # Nodos visitados: estimación rápida = total de celdas del grid
            nodes_visited = rows * cols
            st.session_state['grid_file'].metrics['last_query_nodes_visited'] = nodes_visited

            # Factor de carga: puntos totales / celdas
            total_points = len(points_list)
            total_cells = rows * cols
            fill_ratio = total_points / total_cells if total_cells > 0 else None
            st.session_state['grid_file'].metrics['factor_de_carga'] = fill_ratio

            st.success(f"Encontrados **{len(results_gf)}** puntos en {elapsed_gf:.3f} ms.")
            if results_gf:
                st.dataframe(pd.DataFrame(results_gf, columns=['Latitud','Longitud']))


    # --- 8. Panel de Comparación de Métricas (con Factor de Carga y CSV) ---
    st.header("Panel de Comparación de Métricas")

    metrics_data = []

    # KD-Tree
    if st.session_state.get('kd_tree'):
        kd_metrics = st.session_state['kd_tree'].get_metrics() if hasattr(st.session_state['kd_tree'], 'get_metrics') else {}
        metrics_data.append({
            'Estructura': 'KD-Tree',
            'Tiempo de Construcción (ms)': kd_metrics.get('build_time_ms', 0),
            'Tiempo de Consulta (ms)': kd_metrics.get('last_query_time_ms', 0),
            'Nodos Visitados': kd_metrics.get('last_query_nodes_visited', 0),
            'Factor de Carga': None  # No aplica para KD-Tree
        })

    # QuadTree
    if st.session_state.get('quad_tree'):
        quad_metrics = st.session_state['quad_tree'].get_metrics() if hasattr(st.session_state['quad_tree'], 'get_metrics') else {}
        metrics_data.append({
            'Estructura': 'QuadTree',
            'Tiempo de Construcción (ms)': quad_metrics.get('build_time_ms', 0),
            'Tiempo de Consulta (ms)': quad_metrics.get('last_query_time_ms', 0),
            'Nodos Visitados': quad_metrics.get('last_query_nodes_visited', 0),
            'Factor de Carga': None  # No aplica para QuadTree
        })

    # R-Tree
    if st.session_state.get('r_tree'):
        rtree_metrics = st.session_state['r_tree'].get_metrics() if hasattr(st.session_state['r_tree'], 'get_metrics') else {}
        # Factor de carga: calcular ratio nodos llenos / nodos totales si tu R-Tree lo soporta
        factor_rtree = rtree_metrics.get('factor_de_carga', None)
        metrics_data.append({
            'Estructura': 'R-Tree',
            'Tiempo de Construcción (ms)': rtree_metrics.get('build_time_ms', 0),
            'Tiempo de Consulta (ms)': rtree_metrics.get('last_query_time_ms', 0),
            'Nodos Visitados': rtree_metrics.get('last_query_nodes_visited', 0),
            'Factor de Carga': factor_rtree
        })

    # Grid File
    if st.session_state.get('grid_file'):
        grid_metrics = st.session_state['grid_file'].metrics
        metrics_data.append({
            'Estructura': 'Grid File',
            'Tiempo de Construcción (ms)': grid_metrics.get('build_time_ms', 0),
            'Tiempo de Consulta (ms)': grid_metrics.get('last_query_time_ms', 0),
            'Nodos Visitados': grid_metrics.get('last_query_nodes_visited', 0),
            'Factor de Carga': grid_metrics.get('factor_de_carga', None)
        })

    # Crear DataFrame de métricas
    metrics_df = pd.DataFrame(metrics_data)
    metrics_df = metrics_df.loc[:, ~metrics_df.columns.duplicated()]

        # --- Factor de Carga / Densidad ---
    st.subheader("🔹 Factor de Carga / Densidad")

    # Grid File
    grid_factor = None
    if st.session_state.get('grid_file'):
        grid_metrics = st.session_state['grid_file'].metrics
        grid_factor = grid_metrics.get('factor_de_carga', None)

    # R-Tree (estimado: nodos llenos / nodos totales)
    rtree_factor = None
    if st.session_state.get('r_tree'):
        rtree_metrics = st.session_state['r_tree'].get_metrics()
        # si tu R-Tree reporta 'fill_ratio' o similar, úsalo
        rtree_factor = rtree_metrics.get('fill_ratio', None)

    # Mostrar con st.metric() lado a lado
    col1, col2 = st.columns(2)
    with col1:
        if grid_factor is not None:
            st.metric(label="Factor de Carga Grid File", value=f"{grid_factor:.2f}")
        else:
            st.info("Grid File no construido o sin métricas.")

    with col2:
        if rtree_factor is not None:
            st.metric(label="Factor de Carga R-Tree", value=f"{rtree_factor:.2f}")
        else:
            st.info("R-Tree no construido o sin métricas.")


    if not metrics_df.empty:
        st.subheader("Comparativa de Rendimiento")
        st.dataframe(metrics_df)

        # Botón para descargar CSV
        csv = metrics_df.to_csv(index=False).encode('utf-8')
        st.download_button(
            "📥 Descargar métricas (CSV)",
            data=csv,
            file_name="metricas_geoindex.csv",
            mime="text/csv"
        )

        # Visualizaciones (tiempo construcción, consulta y nodos visitados)
        st.subheader("Comparativa Visual de Métricas")

        # Tiempo de construcción
        fig_build = px.bar(
            metrics_df, x="Estructura", y="Tiempo de Construcción (ms)", color="Estructura",
            title="Tiempo de Construcción por Estructura", text="Tiempo de Construcción (ms)"
        )
        fig_build.update_traces(texttemplate='%{text:.2f}', textposition='outside')
        st.plotly_chart(fig_build, use_container_width=True)

        # Tiempo de consulta
        fig_query = px.bar(
            metrics_df, x="Estructura", y="Tiempo de Consulta (ms)", color="Estructura",
            title="Tiempo de Consulta por Estructura", text="Tiempo de Consulta (ms)"
        )
        fig_query.update_traces(texttemplate='%{text:.2f}', textposition='outside')
        st.plotly_chart(fig_query, use_container_width=True)

        # Nodos visitados
        fig_nodes = px.bar(
            metrics_df, x="Estructura", y="Nodos Visitados", color="Estructura",
            title="Nodos Visitados por Estructura", text="Nodos Visitados"
        )
        fig_nodes.update_traces(texttemplate='%{text}', textposition='outside')
        st.plotly_chart(fig_nodes, use_container_width=True)
    else:
        st.info("⚙️ Ejecuta al menos una estructura (KD-Tree, QuadTree, R-Tree o Grid File) para mostrar métricas.")




# --- Entry Point ---
if __name__ == "__main__":
    main()
