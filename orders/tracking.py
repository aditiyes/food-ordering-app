TRACKING_STEPS = (
    ("PLACED", "Order placed"),
    ("CONFIRMED", "Confirmed"),
    ("PREPARING", "Preparing"),
    ("OUT_FOR_DELIVERY", "Out for delivery"),
    ("DELIVERED", "Delivered"),
)

TRACKING_STATUSES = tuple(status for status, _ in TRACKING_STEPS)


def get_tracking_steps(current_status):
    try:
        current_index = TRACKING_STATUSES.index(current_status)
    except ValueError:
        current_index = -1

    return [
        {
            "status": status,
            "label": label,
            "complete": current_index >= index,
            "current": current_status == status,
        }
        for index, (status, label) in enumerate(TRACKING_STEPS)
    ]
