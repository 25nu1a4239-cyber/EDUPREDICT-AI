"""Model evaluation helpers."""

from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score, roc_auc_score


def evaluate_binary(y_true, y_pred, y_probability=None):
    labels = sorted(set(y_true))
    result = {
        "precision": precision_score(y_true, y_pred, zero_division=0),
        "recall": recall_score(y_true, y_pred, zero_division=0),
        "f1": f1_score(y_true, y_pred, zero_division=0),
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=[0, 1]).tolist(),
    }
    if y_probability is not None and len(labels) == 2:
        result["roc_auc"] = roc_auc_score(y_true, y_probability)
    else:
        result["roc_auc"] = None
    return result
