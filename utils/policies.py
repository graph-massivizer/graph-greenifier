allocation_policies = [
    {
        "type": "prefab",
        "policyName": "Mem"
    },
    {
        "type": "prefab",
        "policyName": "Duration"
    },
    {
        "type": "prefab",
        "policyName": "EnergyConsumption"
    },
    {
        "type": "timeshift",
        "filters": [
            {
                "type": "Compute"
            },
            {
                "type": "VCpu",
                "allocationRatio": 1.0
            },
            {
                "type": "Ram",
                "allocationRatio": 1.5
            }
        ],
        "weighers": [
            {
                "type": "EnergyConsumption",
                "multiplier": -1.0
            }
        ],
        "forecast": True,
        "taskStopper": {
            "forecastThreshold": 0.4
        },
        "memorize": False
    }
]


def getPolicies(num_policies):
    if num_policies > len(allocation_policies):
        raise ValueError(f"num_policies must be less than or equal to {len(allocation_policies)}")
    return allocation_policies[:num_policies]