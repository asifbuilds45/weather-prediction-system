4# train_model.py — Model Training Module
# Preserves original logic from train_test.py

import pandas as pd
import joblib
import os
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix


def train(preprocessed_csv="preprocessed_weather_data.csv", model_path="weather_model.pkl"):
    

    # 1. Load Preprocessed Data
    if not os.path.exists(preprocessed_csv):
        raise FileNotFoundError(
            f"{preprocessed_csv} not found. Run preprocess.py first."
        )

    data = pd.read_csv(preprocessed_csv)
    print("Dataset Loaded:", data.shape)

    # 2. Split Features & Target
    X = data.drop('Weather Condition', axis=1)
    y = data['Weather Condition']

    # 3. Train-Test Split
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )
    print("Training:", X_train.shape, "| Testing:", X_test.shape)

    # 4. Train Random Forest
    model = RandomForestClassifier(
        n_estimators=100,
        random_state=42,
        class_weight='balanced'
    )
    model.fit(X_train, y_train)
    print("\n✅ Model Training Completed!")

    # 5. Evaluate
    y_pred = model.predict(X_test)
    acc    = accuracy_score(y_test, y_pred)
    report = classification_report(y_test, y_pred, output_dict=True)
    cm     = confusion_matrix(y_test, y_pred)

    print(f"\nAccuracy: {acc:.4f}")
    print("\nClassification Report:")
    print(classification_report(y_test, y_pred))
    print("\nConfusion Matrix:")
    print(cm)

    # 6. Save Model
    joblib.dump(model, model_path)
    print(f"\n✅ Model saved → {model_path}")

    return model, acc, report


if __name__ == "__main__":
    train()
