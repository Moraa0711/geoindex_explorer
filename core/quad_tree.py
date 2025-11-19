# core/quad_tree.py
import time

class Boundary:
    def __init__(self, x_center, y_center, width, height):
        self.x_center = x_center
        self.y_center = y_center
        self.width = width
        self.height = height
        self.x_min = x_center - width / 2
        self.x_max = x_center + width / 2
        self.y_min = y_center - height / 2
        self.y_max = y_center + height / 2

    def contains(self, point):
        return (point[0] >= self.x_min and point[0] < self.x_max and
                point[1] >= self.y_min and point[1] < self.y_max)

    def intersects(self, query_rect):
        q_min_x, q_max_x, q_min_y, q_max_y = query_rect
        return not (q_max_x < self.x_min or q_min_x > self.x_max or q_max_y < self.y_min or q_min_y > self.y_max)

class QuadTree:
    def __init__(self, boundary=None, capacity=4):
        # Si se llama sin boundary, lo podremos crear en create()
        self.boundary = boundary
        self.capacity = capacity
        self.points = []
        self.divided = False
        self.northeast = None
        self.northwest = None
        self.southeast = None
        self.southwest = None

        # Métricas estandarizadas
        self.metrics = {
            'build_time_ms': 0.0,
            'last_query_time_ms': 0.0,
            'last_query_nodes_visited': 0
        }

    def subdivide(self):
        x = self.boundary.x_center
        y = self.boundary.y_center
        w = self.boundary.width / 2
        h = self.boundary.height / 2

        self.northwest = QuadTree(Boundary(x - w/2, y + h/2, w, h), self.capacity)
        self.northeast = QuadTree(Boundary(x + w/2, y + h/2, w, h), self.capacity)
        self.southwest = QuadTree(Boundary(x - w/2, y - h/2, w, h), self.capacity)
        self.southeast = QuadTree(Boundary(x + w/2, y - h/2, w, h), self.capacity)

        self.divided = True

    def insert(self, point):
        if not self.boundary.contains(point):
            return False

        if len(self.points) < self.capacity:
            self.points.append(point)
            return True
        else:
            if not self.divided:
                self.subdivide()
            if self.northeast.insert(point): return True
            if self.northwest.insert(point): return True
            if self.southeast.insert(point): return True
            if self.southwest.insert(point): return True
            return False

    def build_tree(self, points, x_min=-180, x_max=180, y_min=-90, y_max=90, max_points=4):
        self.boundary = Boundary((x_min + x_max)/2, (y_min + y_max)/2, x_max - x_min, y_max - y_min)
        for p in points:
            self.insert(p)
        return self

    def create(self, points, boundary_rect=None, max_points=4):
        """Construir QuadTree y medir tiempo. Si se pasa boundary_rect lo usamos."""
        t0 = time.perf_counter()
        if boundary_rect:
            cx, cy, width, height = boundary_rect
            self.boundary = Boundary(cx, cy, width, height)
        else:
            # Si no hay boundary, generar a partir de puntos min/max
            xs = [p[0] for p in points]
            ys = [p[1] for p in points]
            x_min, x_max = min(xs), max(xs)
            y_min, y_max = min(ys), max(ys)
            self.boundary = Boundary((x_min + x_max)/2, (y_min + y_max)/2, (x_max - x_min) or 1.0, (y_max - y_min) or 1.0)

        self.capacity = max_points
        self.points = []
        self.divided = False
        self.northeast = self.northwest = self.southeast = self.southwest = None

        for p in points:
            self.insert(p)

        t1 = time.perf_counter()
        self.metrics['build_time_ms'] = (t1 - t0) * 1000.0
        return self

    def _range_search_recursive(self, node, query_rect, results):
        if node is None or node.boundary is None:
            return

        # contar nodo visitado
        self.metrics['last_query_nodes_visited'] += 1

        if not node.boundary.intersects(query_rect):
            return

        # verificar puntos en este nodo
        for point in node.points or []:
            if (query_rect[0] <= point[0] <= query_rect[1]) and (query_rect[2] <= point[1] <= query_rect[3]):
                results.append(point)

        if node.divided:
            self._range_search_recursive(node.northwest, query_rect, results)
            self._range_search_recursive(node.northeast, query_rect, results)
            self._range_search_recursive(node.southwest, query_rect, results)
            self._range_search_recursive(node.southeast, query_rect, results)

    def query_range(self, query_rect):
        """query_rect = (min_x, max_x, min_y, max_y)"""
        if not self.boundary:
            self.metrics['last_query_time_ms'] = 0.0
            self.metrics['last_query_nodes_visited'] = 0
            return []

        self.metrics['last_query_nodes_visited'] = 0
        results = []
        t0 = time.perf_counter()
        # Como implementamos la estructura en la misma instancia raiz, iniciamos la recursión en self
        self._range_search_recursive(self, query_rect, results)
        t1 = time.perf_counter()

        self.metrics['last_query_time_ms'] = (t1 - t0) * 1000.0
        return results

    def get_metrics(self):
        return self.metrics
