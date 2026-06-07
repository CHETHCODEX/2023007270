from typing import List, Dict, Any

def solve_knapsack(vehicles: List[Dict[str, Any]], capacity: int) -> Dict[str, Any]:
    """
    Solves the 0-1 Knapsack problem for vehicle scheduling.
    
    Parameters:
    - vehicles: List of dicts, each with keys 'TaskID', 'Duration', 'Impact'.
    - capacity: Available mechanic-hours budget.
    
    Returns:
    - A dict containing:
      - 'vehicles': List of selected vehicles
      - 'total_duration': Sum of selected vehicle durations
      - 'total_impact': Sum of selected vehicle impacts
      - 'unused_hours': Remaining budget hours
    """
    if not vehicles or capacity <= 0:
        return {
            "vehicles": [],
            "total_duration": 0,
            "total_impact": 0,
            "unused_hours": capacity
        }

    # Filter out vehicles that exceed capacity alone to optimize
    valid_vehicles = [v for v in vehicles if v.get("Duration", 0) <= capacity]
    n = len(valid_vehicles)

    if n == 0:
        return {
            "vehicles": [],
            "total_duration": 0,
            "total_impact": 0,
            "unused_hours": capacity
        }

    # dp[i][w] will store the maximum impact using the first i vehicles with capacity w
    dp = [[0] * (capacity + 1) for _ in range(n + 1)]

    for i in range(1, n + 1):
        v = valid_vehicles[i - 1]
        duration = v.get("Duration", 0)
        impact = v.get("Impact", 0)
        for w in range(capacity + 1):
            if duration <= w:
                dp[i][w] = max(dp[i - 1][w], dp[i - 1][w - duration] + impact)
            else:
                dp[i][w] = dp[i - 1][w]

    # Backtrack to find selected items
    selected = []
    w = capacity
    for i in range(n, 0, -1):
        # If the value comes from dp[i-1][w - duration] + impact, it was selected
        v = valid_vehicles[i - 1]
        duration = v.get("Duration", 0)
        impact = v.get("Impact", 0)
        
        # Check if selected
        if dp[i][w] != dp[i - 1][w]:
            selected.append(v)
            w -= duration

    # Reverse selection to preserve order
    selected.reverse()

    total_duration = sum(v.get("Duration", 0) for v in selected)
    total_impact = sum(v.get("Impact", 0) for v in selected)

    return {
        "vehicles": selected,
        "total_duration": total_duration,
        "total_impact": total_impact,
        "unused_hours": capacity - total_duration
    }
