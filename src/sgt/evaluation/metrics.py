import numpy as np
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)


class Evaluator:
    """
    Computes standard metrics for attack detection models.
    """
    @staticmethod
    def evaluate(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
        acc = accuracy_score(y_true, y_pred)
        prec = precision_score(y_true, y_pred, zero_division=0)
        rec = recall_score(y_true, y_pred, zero_division=0)
        f1 = f1_score(y_true, y_pred, zero_division=0)
        
        cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
        if cm.shape == (2, 2):
            tn, fp, _fn, _tp = cm.ravel()
            fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
        else:
            fpr = 0.0
            
        return {
            "Accuracy": float(acc),
            "Precision": float(prec),
            "Recall": float(rec),
            "F1-Score": float(f1),
            "FPR": float(fpr)
        }
    
    @staticmethod
    def detection_delay(y_true: np.ndarray, y_pred: np.ndarray) -> float:
        """
        Calculates the average delay in timesteps between an attack starting and it being detected.
        Assumes 1D arrays over time for a single sensor.
        """
        # Very simple delay heuristic: find the first 1 in a block of 1s.
        # This function can be expanded.
        diff_true = np.diff(np.concatenate(([0], y_true)))
        attack_starts = np.where(diff_true == 1)[0]
        
        delays = []
        for start in attack_starts:
            # find next predicted 1
            detect_idx = -1
            for i in range(start, len(y_pred)):
                if y_true[i] == 0:
                    break # attack ended
                if y_pred[i] == 1:
                    detect_idx = i
                    break
            if detect_idx != -1:
                delays.append(detect_idx - start)
            else:
                # Undetected during the window
                delays.append(float('inf'))
                
        if not delays:
            return 0.0
            
        valid_delays = [d for d in delays if d != float('inf')]
        return float(np.mean(valid_delays)) if valid_delays else -1.0
