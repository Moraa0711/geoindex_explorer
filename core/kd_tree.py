# core/kd_tree.py
import time
import numpy as np

class KDNode:
    def __init__(self, point=None, axis=None, left=None, right=None, depth=0):
        self.point = point
        self.axis = axis
        self.left = left
        self.right = right
        self.depth = depth

class KDTree:
    def __init__(self):
        self.root = None
        self.dimension = 2
        # Métricas estandarizadas
        self.metrics = {
            'build_time_ms': 0.0,
            'last_query_time_ms': 0.0,
            'last_query_nodes_visited': 0
        }

    def build_tree(self, points, depth=0):
        if not points:
            return None

        k = self.dimension
        axis = depth % k

        points.sort(key=lambda x: x[axis])
        median_index = len(points) // 2
        median_point = points[median_index]

        node = KDNode(point=median_point, axis=axis, depth=depth)
        node.left = self.build_tree(points[:median_index], depth + 1)
        node.right = self.build_tree(points[median_index + 1:], depth + 1)

        return node

    def create(self, data):
        """Construir el árbol a partir de una lista de puntos [[x,y], ...] y medir tiempo."""
        t0 = time.perf_counter()
        data_list = [list(p) for p in data]
        self.root = self.build_tree(data_list)
        t1 = time.perf_counter()
        self.metrics['build_time_ms'] = (t1 - t0) * 1000.0
        return self.root

    def get_root(self):
        return self.root

    def _range_search_recursive(self, node, query_rect, results):
        """Auxiliar recursiva. query_rect = (min_x, max_x, min_y, max_y)"""
        if node is None:
            return

        # Contar nodo visitado
        self.metrics['last_query_nodes_visited'] += 1

        point_x, point_y = node.point
        min_x, max_x, min_y, max_y = query_rect

        if (min_x <= point_x <= max_x) and (min_y <= point_y <= max_y):
            results.append(node.point)

        axis = node.axis
        if axis == 0:
            if min_x <= point_x and node.left:
                self._range_search_recursive(node.left, query_rect, results)
            if max_x > point_x and node.right:
                self._range_search_recursive(node.right, query_rect, results)
        else:
            if min_y <= point_y and node.left:
                self._range_search_recursive(node.left, query_rect, results)
            if max_y > point_y and node.right:
                self._range_search_recursive(node.right, query_rect, results)

    def query_range(self, query_rect):
        """Ejecuta búsqueda de rango y actualiza métricas de tiempo y nodos visitados."""
        if not self.root:
            # Reiniciar métricas de consulta
            self.metrics['last_query_time_ms'] = 0.0
            self.metrics['last_query_nodes_visited'] = 0
            return []

        self.metrics['last_query_nodes_visited'] = 0
        results = []
        t0 = time.perf_counter()
        self._range_search_recursive(self.root, query_rect, results)
        t1 = time.perf_counter()

        self.metrics['last_query_time_ms'] = (t1 - t0) * 1000.0
        return results

    def get_division_lines(self, node=None, min_x=-180, max_x=180, min_y=-90, max_y=90, lines=None):
        if node is None:
            node = self.root
        if lines is None:
            lines = []

        if node is None:
            return lines

        if node.axis == 0:
            lines.append({
                'from_lat': min_x,
                'from_lon': node.point[1],
                'to_lat': max_x,
                'to_lon': node.point[1],
                'axis': 'X'
            })
            if node.left:
                self.get_division_lines(node.left, min_x, node.point[0], min_y, max_y, lines)
            if node.right:
                self.get_division_lines(node.right, node.point[0], max_x, min_y, max_y, lines)
        else:
            lines.append({
                'from_lat': node.point[0],
                'from_lon': min_y,
                'to_lat': node.point[0],
                'to_lon': max_y,
                'axis': 'Y'
            })
            if node.left:
                self.get_division_lines(node.left, min_x, max_x, min_y, node.point[1], lines)
            if node.right:
                self.get_division_lines(node.right, min_x, max_x, node.point[1], max_y, lines)

        return lines

    def get_metrics(self):
        return self.metrics
