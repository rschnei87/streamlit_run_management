SCRIPT_CONFIGS = {
    "process_1.py": {
        "label": "Process 1",
        "fields": [
            {
                "key": "customer_id",
                "label": "Customer ID",
                "type": "text",
                "default": "acme-001",
            },
            {
                "key": "batch_size",
                "label": "Batch Size",
                "type": "number",
                "default": 100,
                "min": 1,
                "max": 10000,
                "step": 1,
            },
            {
                "key": "dry_run",
                "label": "Dry Run",
                "type": "checkbox",
                "default": True,
            },
        ],
    },
    "process_2.py": {
        "label": "Process 2",
        "fields": [
            {
                "key": "source_table",
                "label": "Source Table",
                "type": "select",
                "default": "events",
                "options": ["events", "orders", "customers"],
            },
            {
                "key": "lookback_days",
                "label": "Lookback Days",
                "type": "number",
                "default": 7,
                "min": 1,
                "max": 365,
                "step": 1,
            },
            {
                "key": "notification_email",
                "label": "Notification Email",
                "type": "text",
                "default": "ops@example.com",
            },
        ],
    },
    "process_3.py": {
        "label": "Process 3",
        "fields": [
            {
                "key": "model_name",
                "label": "Model Name",
                "type": "select",
                "default": "baseline",
                "options": ["baseline", "experimental", "production"],
            },
            {
                "key": "threshold",
                "label": "Threshold",
                "type": "number",
                "default": 0.8,
                "min": 0.0,
                "max": 1.0,
                "step": 0.05,
            },
            {
                "key": "include_debug_output",
                "label": "Include Debug Output",
                "type": "checkbox",
                "default": False,
            },
        ],
    },
}


ALLOWED_SCRIPTS = set(SCRIPT_CONFIGS)
