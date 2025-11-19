from rtree import index
import time

class RTreeIndex:
    def __init__(self):
        self.idx = None
        self.points = []
        self.metrics = {
            "build_time_ms": 0,
            "last_query_time_ms": 0,
            "last_query_nodes_visited": 0
        }

    def create(self, points):
        """Crea el índice R-Tree con una lista de puntos [(lat, lon), ...]"""
        t0 = time.perf_counter()

        # Definir propiedades del índice (por defecto está bien)
        p = index.Property()
        self.idx = index.Index(properties=p)

        self.points = points
        for i, (lat, lon) in enumerate(points):
            # Insertar cada punto como una "caja" mínima (lat, lon, lat, lon)
            self.idx.insert(i, (lat, lon, lat, lon))

        t1 = time.perf_counter()
        self.metrics["build_time_ms"] = (t1 - t0) * 1000

    def query_range(self, query_rect):
        """Consulta los puntos dentro del rectángulo (min_lat, max_lat, min_lon, max_lon)."""
        min_lat, max_lat, min_lon, max_lon = query_rect
        t0 = time.perf_counter()
        results = list(self.idx.intersection((min_lat, min_lon, max_lat, max_lon)))
        t1 = time.perf_counter()

        self.metrics["last_query_time_ms"] = (t1 - t0) * 1000
        self.metrics["last_query_nodes_visited"] = len(results)

        return [self.points[i] for i in results]

    def get_metrics(self):
        """Devuelve las métricas registradas."""
        return self.metrics
