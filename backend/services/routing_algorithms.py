"""Additional route-search algorithms for directed OSM road graphs.

Each function returns a list of nodes, like NetworkX's path functions.
The existing routing service computes the route's geometry, travel time and
distance from that list so all six algorithms use the same reporting method.
"""
from collections import deque
from heapq import heappop, heappush
from itertools import count
import math

import networkx as nx
import osmnx as ox


def _check_nodes(graph: nx.MultiDiGraph, origin: int, destination: int) -> None:
    if origin not in graph or destination not in graph:
        raise nx.NodeNotFound("Origin or destination is not in the road graph.")


def _reconstruct_path(parent: dict, destination: int) -> list[int]:
    path = []
    current = destination
    while current is not None:
        path.append(current)
        current = parent[current]
    return path[::-1]


def bfs_path(graph: nx.MultiDiGraph, origin: int, destination: int) -> list[int]:
    """Breadth-first search: minimizes the number of directed edges, not time."""
    _check_nodes(graph, origin, destination)
    frontier = deque([origin])
    parent = {origin: None}

    while frontier:
        node = frontier.popleft()
        if node == destination:
            return _reconstruct_path(parent, destination)

        # successors() respects one-way streets.
        for neighbor in graph.successors(node):
            if neighbor not in parent:
                parent[neighbor] = node
                frontier.append(neighbor)

    raise nx.NetworkXNoPath("No path between origin and destination.")


def greedy_best_first_path(
    graph: nx.MultiDiGraph, origin: int, destination: int
) -> list[int]:
    """Greedy best-first search: expands nodes closest to the goal as the crow flies."""
    _check_nodes(graph, origin, destination)
    goal = graph.nodes[destination]

    def heuristic(node: int) -> float:
        current = graph.nodes[node]
        return float(
            ox.distance.great_circle(
                current["y"], current["x"], goal["y"], goal["x"]
            )
        )

    sequence = count()
    frontier = [(heuristic(origin), next(sequence), origin)]
    parent = {origin: None}

    while frontier:
        _, _, node = heappop(frontier)
        if node == destination:
            return _reconstruct_path(parent, destination)

        for neighbor in graph.successors(node):
            if neighbor not in parent:
                parent[neighbor] = node
                # Unlike A*, priority is h(n) alone, not g(n) + h(n).
                heappush(frontier, (heuristic(neighbor), next(sequence), neighbor))

    raise nx.NetworkXNoPath("No path between origin and destination.")


def bellman_ford_path(
    graph: nx.MultiDiGraph, origin: int, destination: int
) -> list[int]:
    """Queue-based Bellman-Ford relaxation for finite, nonnegative road times.

    Only nodes whose labels change are scheduled for another relaxation.
    All reachable labels converge before the destination path is returned.
    Negative travel times are invalid in this application and are rejected.
    """
    _check_nodes(graph, origin, destination)
    if origin == destination:
        return [origin]

    distances = {origin: 0.0}
    parent = {origin: None}
    frontier = deque([origin])
    queued = {origin}

    while frontier:
        node = frontier.popleft()
        queued.remove(node)

        for neighbor, edges in graph[node].items():
            # Parallel road segments: use the fastest edge, matching the
            # existing route geometry and time calculations.
            weight = min(float(edge["travel_time"]) for edge in edges.values())
            if not math.isfinite(weight) or weight < 0:
                raise ValueError("Road travel times must be finite and nonnegative.")
            candidate = distances[node] + weight
            if candidate < distances.get(neighbor, math.inf):
                distances[neighbor] = candidate
                parent[neighbor] = node
                if neighbor not in queued:
                    queued.add(neighbor)
                    frontier.append(neighbor)

    if destination not in distances:
        raise nx.NetworkXNoPath("No path between origin and destination.")

    return _reconstruct_path(parent, destination)
