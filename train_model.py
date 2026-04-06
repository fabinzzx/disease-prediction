import pandas as pd
import numpy as np
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier, VotingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, classification_report
import pickle
import json

def train():
    # Load data
    train_data = pd.read_csv('Training.csv')
    test_data = pd.read_csv('Testing.csv')

    # Data cleaning: remove 'Unnamed: 133' if exists
    if 'Unnamed: 133' in train_data.columns:
        train_data = train_data.drop('Unnamed: 133', axis=1)
    if 'Unnamed: 133' in test_data.columns:
        test_data = test_data.drop('Unnamed: 133', axis=1)

    X_train = train_data.drop('prognosis', axis=1)
    y_train = train_data['prognosis']
    X_test = test_data.drop('prognosis', axis=1)
    y_test = test_data['prognosis']

    symptoms = list(X_train.columns)
    with open('symptoms.json', 'w') as f:
        json.dump(symptoms, f)

    print(f"Training on {len(symptoms)} symptoms for {len(y_train.unique())} diseases.")

    # Individual Models
    dt = DecisionTreeClassifier(random_state=42)
    rf = RandomForestClassifier(n_estimators=100, random_state=42)
    lr = LogisticRegression(max_iter=1000, random_state=42)

    # Ensemble: Voting Classifier (Hard/Soft)
    ensemble = VotingClassifier(
        estimators=[('dt', dt), ('rf', rf), ('lr', lr)],
        voting='soft' # We need soft voting for probabilities
    )

    # Train individual models to compare & get feature importance
    rf.fit(X_train, y_train)
    rf_acc = accuracy_score(y_test, rf.predict(X_test))
    print(f"Random Forest Accuracy: {rf_acc * 100:.2f}%")

    dt.fit(X_train, y_train)
    dt_acc = accuracy_score(y_test, dt.predict(X_test))
    print(f"Decision Tree Accuracy: {dt_acc * 100:.2f}%")

    lr.fit(X_train, y_train)
    lr_acc = accuracy_score(y_test, lr.predict(X_test))
    print(f"Logistic Regression Accuracy: {lr_acc * 100:.2f}%")

    # Train Ensemble
    ensemble.fit(X_train, y_train)
    ens_pred = ensemble.predict(X_test)
    ens_acc = accuracy_score(y_test, ens_pred)
    print(f"Ensemble Voting Classifier Accuracy: {ens_acc * 100:.2f}%")

    # Get Feature Importance from Random Forest component
    importance = rf.feature_importances_
    feature_importance_map = {symptoms[i]: float(importance[i]) for i in range(len(symptoms))}
    
    # Save Metadata
    meta = {
        'model_metrics': {
            'accuracy': float(ens_acc),
            'rf_acc': float(rf_acc),
            'dt_acc': float(dt_acc),
            'lr_acc': float(lr_acc),
        },
        'feature_importance_top_10': sorted(feature_importance_map.items(), key=lambda x: x[1], reverse=True)[:10],
        'feature_importance_full': feature_importance_map,
        'report': classification_report(y_test, ens_pred, output_dict=True)
    }
    
    with open('model_meta.json', 'w') as f:
        json.dump(meta, f)

    # Save Ensemble Model
    with open('disease_predictor_model.pkl', 'wb') as f:
        pickle.dump(ensemble, f)
    
    print("\nMaster Upgrade Ensemble model saved as 'disease_predictor_model.pkl'")

if __name__ == "__main__":
    train()
