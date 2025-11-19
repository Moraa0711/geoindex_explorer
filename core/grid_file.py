# core/grid_file.py
import time
import math
from collections import defaultdict

class GridFile:
    def __init__(self, rows=10, cols=10):
        # número de celdas en cada dimensión
        self.rows = rows
        self.cols = cols
        self.grid = None  # dict (r,c) -> list of points
        self.x_min = None
        self.x_max = None
        self.y_min = None
        self.y_max = None
        self.cell_width = None
        self.cell_height = None

        self.metrics = {
            'build_time_ms': 0.0,
            'last_query_time_ms': 0.0,
            'last_query_cells_visited': 0,
            'factor_de_carga': 0.0  # avg occupancy / capacity (capacity here = 1 per slot simulado)
        }

    def _cell_index(self, x, y):
        # clamp and compute integer cell coords
        cx = int((x - self.x_min) / self.cell_width)
        cy = int((y - self.y_min) / self.cell_height)
        cx = max(0, min(self.cols - 1, cx))
        cy = max(0, min(self.rows - 1, cy))
        return cx, cy

    def create(self, points, rows=None, cols=None):
        """
        points: list of (x,y)
        rows, cols: optional overriding the grid resolution
        """
        if rows: self.rows = rows
        if cols: self.cols = cols

        t0 = time.perf_counter()
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        self.x_min, self.x_max = (min(xs), max(xs)) if xs else (0, 0)
        self.y_min, self.y_max = (min(ys), max(ys)) if ys else (0, 0)

        # if degenerate range, expand a bit
        if self.x_min == self.x_max:
            self.x_max = self.x_min + 1.0
        if self.y_min == self.y_max:
            self.y_max = self.y_min + 1.0

        self.cell_width = (self.x_max - self.x_min) / self.cols
        self.cell_height = (self.y_max - self.y_min) / self.rows

        self.grid = defaultdict(list)
        for p in points:
            cx, cy = self._cell_index(p[0], p[1])
            self.grid[(cx, cy)].append(p)

        t1 = time.perf_counter()
        self.metrics['build_time_ms'] = (t1 - t0) * 1000.0

        # factor de carga: avg elementos por celda (non-empty) / total cells
        total_points = len(points)
        non_empty = sum(1 for v in self.grid.values() if v)
        avg_occupancy = (total_points / non_empty) if non_empty else 0
        self.metrics['factor_de_carga'] = avg_occupancy

        return self

    def query_range(self, query_rect):
        """
        query_rect = (min_x, max_x, min_y, max_y)
        """
        if self.grid is None:
            self.metrics['last_query_time_ms'] = 0.0
            self.metrics['last_query_cells_visited'] = 0
            return []

        qmin_x, qmax_x, qmin_y, qmax_y = query_rect

        # find cell range overlapping
        cmin_x, cmin_y = self._cell_index(qmin_x, qmin_y)
        cmax_x, cmax_y = self._cell_index(qmax_x, qmax_y)

        t0 = time.perf_counter()
        results = []
        cells_visited = 0
        for cx in range(cmin_x, cmax_x + 1):
            for cy in range(cmin_y, cmax_y + 1):
                cells_visited += 1
                for p in self.grid.get((cx, cy), []):
                    if qmin_x <= p[0] <= qmax_x and qmin_y <= p[1] <= qmax_y:
                        results.append(p)
        t1 = time.perf_counter()

        self.metrics['last_query_time_ms'] = (t1 - t0) * 1000.0
        self.metrics['last_query_cells_visited'] = cells_visited
        return results

    def get_metrics(self):
        return self.metrics
