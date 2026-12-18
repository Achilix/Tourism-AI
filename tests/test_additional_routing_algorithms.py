"""Tests for Maria's three additional search methods."""

import networkx as nx
import pytest

from backend.schemas.itinerary import ItineraryRequest
from backend.services.osm_routes import _route_between, OSMRouteError, apply_osm_route
from backend.services.routing_algorithms import (
    bellman_ford_path,
    bfs_path,
    greedy_best_first_path,
)


def choice_graph():
    graph = nx.MultiDiGraph(crs="EPSG:4326")
    # A direct but slow edge vs a faster route consisting of two segments.
    graph.add_node(1, x=-8.0, y=31.6)
    graph.add_node(2, x=-7.9995, y=31.6)
    graph.add_node(3, x=-7.999, y=31.6)
    graph.add_node(4, x=-8.1, y=31.7)  # isolated
    graph.add_edge(1, 3, length=100.0, travel_time=180.0)
    graph.add_edge(1, 2, length=50.0, travel_time=20.0)
    graph.add_edge(1, 2, length=55.0, travel_time=120.0)
    graph.add_edge(2, 3, length=50.0, travel_time=20.0)
    return graph


def test_bellman_ford_matches_weighted_dijkstra_and_parallel_edges():
    graph = choice_graph()
    assert bellman_ford_path(graph, 1, 3) == [1, 2, 3]
    assert _route_between(graph, 1, 3, "bellman_ford") == _route_between(
        graph, 1, 3, "dijkstra"
    )
    assert _route_between(graph, 1, 3, "bellman_ford")[:2] == (40, 100)


@pytest.mark.parametrize(
    "algorithm, search",
    [("bfs", bfs_path), ("greedy_best_first", greedy_best_first_path)],
)
def test_nonweighted_search_is_not_guaranteed_fastest(algorithm, search):
    graph = choice_graph()
    assert search(graph, 1, 3) == [1, 3]
    assert _route_between(graph, 1, 3, algorithm)[:2] == (180, 100)


@pytest.mark.parametrize(
    "algorithm, search",
    [
        ("bellman_ford", bellman_ford_path),
        ("bfs", bfs_path),
        ("greedy_best_first", greedy_best_first_path),
    ],
)
def test_same_node_no_path_and_one_way_streets(algorithm, search):
    graph = choice_graph()
    assert search(graph, 1, 1) == [1]
    with pytest.raises(nx.NodeNotFound):
        search(graph, 1, 99)
    with pytest.raises(nx.NetworkXNoPath):
        search(graph, 3, 1)
    with pytest.raises(OSMRouteError):
        _route_between(graph, 1, 4, algorithm)


def test_bellman_ford_revisits_node_when_a_better_path_is_found():
    graph = choice_graph()
    graph.add_node(5, x=-7.9985, y=31.6)
    graph.add_edge(3, 5, length=50.0, travel_time=10.0)
    assert bellman_ford_path(graph, 1, 5) == [1, 2, 3, 5]


def test_greedy_can_backtrack_from_a_dead_end():
    graph = choice_graph()
    graph.remove_edge(1, 3)
    graph.add_node(6, x=-7.99901, y=31.6)
    graph.add_edge(1, 6, length=100.0, travel_time=30.0)
    assert greedy_best_first_path(graph, 1, 3) == [1, 2, 3]


@pytest.mark.parametrize(
    "algorithm, expected_time, warning",
    [
        ("bellman_ford", 6, None),
        ("bfs", 8, "BFS minimizes"),
        ("greedy_best_first", 8, "Greedy Best-First Search"),
    ],
)
def test_api_schema_and_route_output(algorithm, expected_time, warning):
    graph = choice_graph()
    request = ItineraryRequest(
        start={"lat": 31.6, "lon": -8.0},
        time_budget_min=30,
        routing_algorithm=algorithm,
    )
    itinerary = {"stops": [{
        "attraction_id": "demo",
        "attraction_name": "Demo",
        "coordinates": {"lat": 31.6, "lon": -7.999},
        "visit_duration_min": 5,
    }], "warnings": []}
    result = apply_osm_route(
        itinerary, request.start.model_dump(), request.time_budget_min,
        graph, request.routing_algorithm
    )
    assert result["total_duration_min"] == expected_time
    assert result["routing_algorithm"] == algorithm
    assert result["route_geojson"]["properties"]["algorithm"] == algorithm
    if warning:
        assert any(warning in item for item in result["warnings"])


def test_bellman_ford_rejects_negative_road_time():
    graph = choice_graph()
    graph.add_edge(1, 2, length=20.0, travel_time=-1.0)
    with pytest.raises(ValueError, match="nonnegative"):
        bellman_ford_path(graph, 1, 3)
