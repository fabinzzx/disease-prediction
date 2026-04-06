from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse, HttpResponse
import pickle
import json
import numpy as np
import os
from django.conf import settings
from .models import PredictionHistory
from django.template.loader import render_to_string
from xhtml2pdf import pisa
import io

# Load model and symptoms
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_PATH = os.path.join(BASE_DIR, 'disease_predictor_model.pkl')
SYMPTOMS_PATH = os.path.join(BASE_DIR, 'symptoms.json')
META_PATH = os.path.join(BASE_DIR, 'model_meta.json')

with open(MODEL_PATH, 'rb') as f:
    model = pickle.load(f)

with open(SYMPTOMS_PATH, 'r') as f:
    all_symptoms = json.load(f)

with open(META_PATH, 'r') as f:
    model_meta = json.load(f)

# Emergency Symptoms List
EMERGENCY_SYMPTOMS = [
    'chest_pain', 'breathlessness', 'paralysis_of_one_side_of_body', 
    'loss_of_balance', 'altered_sensorium', 'coma', 'stiff_neck'
]

def parse_text_to_symptoms(text):
    """
    NLP-style keyword extractor for symptoms.
    Normalizes text and matches against available symptoms.
    """
    text = text.lower().replace('-', ' ').replace('_', ' ')
    detected = []
    # Sort symptoms by length descending to match longer phrases first (e.g., 'chest pain' before 'pain')
    sorted_symptoms = sorted(all_symptoms, key=len, reverse=True)
    
    for s in sorted_symptoms:
        clean_s = s.replace('_', ' ')
        if clean_s in text:
            detected.append(s)
            # Remove from text to avoid double counting
            text = text.replace(clean_s, '')
    
    return detected

def index(request):
    # Group symptoms by their first letter
    grouped_symptoms = {}
    for symptom in all_symptoms:
        clean_name = symptom.replace('_', ' ').capitalize()
        first_letter = clean_name[0]
        if first_letter not in grouped_symptoms:
            grouped_symptoms[first_letter] = []
        grouped_symptoms[first_letter].append({'id': symptom, 'name': clean_name})
    
    history = PredictionHistory.objects.all()[:5]
    
    context = {
        'grouped_symptoms': dict(sorted(grouped_symptoms.items())),
        'history': history,
        'model_accuracy': round(model_meta['model_metrics']['accuracy'] * 100, 2)
    }
    return render(request, 'predictor/index.html', context)

def predict(request):
    if request.method == 'POST':
        # Check if it's text input or checkboxes
        input_type = request.POST.get('input_type', 'checkbox')
        selected_symptoms = []
        
        if input_type == 'text':
            user_text = request.POST.get('user_text', '')
            selected_symptoms = parse_text_to_symptoms(user_text)
        else:
            selected_symptoms = request.POST.getlist('symptoms[]')
        
        if not selected_symptoms:
            return JsonResponse({'error': 'No symptoms detected. Please be more specific or use checkboxes.'}, status=400)

        # Prepare input vector
        input_vector = np.zeros(len(all_symptoms))
        for symptom in selected_symptoms:
            if symptom in all_symptoms:
                idx = all_symptoms.index(symptom)
                input_vector[idx] = 1

        input_vector = input_vector.reshape(1, -1)
        
        # ML Prediction
        probabilities = model.predict_proba(input_vector)[0]
        classes = model.classes_
        top_indices = np.argsort(probabilities)[::-1][:3]
        
        top_results = []
        for i in top_indices:
            top_results.append({
                'disease': classes[i],
                'probability': round(probabilities[i] * 100, 2)
            })

        main_prediction = top_results[0]['disease']
        confidence = top_results[0]['probability']

        # Risk and Emergency Logic
        is_emergency = any(s in selected_symptoms for s in EMERGENCY_SYMPTOMS)
        
        if confidence > 80:
            risk = 'High' if is_emergency else 'Moderate'
            conf_level = 'High'
        elif confidence > 50:
            risk = 'Moderate'
            conf_level = 'Moderate'
        else:
            risk = 'Low'
            conf_level = 'Low'

        # Explainability: Top 3 symptoms that influenced this disease
        # (Based on global feature importance filtered by user selection)
        user_importance = {}
        for s in selected_symptoms:
            user_importance[s] = model_meta['feature_importance_full'].get(s, 0)
        
        explanations = sorted(user_importance.items(), key=lambda x: x[1], reverse=True)[:3]
        explanation_chips = [s[0].replace('_', ' ').capitalize() for s in explanations]

        # Save to History
        history = PredictionHistory.objects.create(
            symptoms=",".join(selected_symptoms),
            predicted_disease=main_prediction,
            confidence=confidence,
            risk_level=risk
        )

        return JsonResponse({
            'prediction': main_prediction,
            'confidence': confidence,
            'confidence_level': conf_level,
            'top_3': top_results,
            'risk': risk,
            'is_emergency': is_emergency,
            'explanation': explanation_chips,
            'history_id': history.id,
            'detected_symptoms': [s.replace('_', ' ').capitalize() for s in selected_symptoms]
        })

    return JsonResponse({'error': 'Invalid request'}, status=405)

def get_follow_up(request):
    """
    Dynamic Questioning: Identify symptoms often seen with the current predicted disease 
    that haven't been selected yet.
    """
    current_symptoms = request.GET.getlist('symptoms[]')
    # Use top prediction from preliminary data if available, or just common correlations
    # For now, let's suggest the top 3 high-importance symptoms for the likely disease context
    # In a real app, this would use a correlation matrix. For hackathon, we pick top features.
    
    suggestions = []
    top_features = model_meta['feature_importance_top_10']
    for feat, imp in top_features:
        if feat not in current_symptoms:
            suggestions.append({'id': feat, 'name': feat.replace('_', ' ').capitalize()})
    
    return JsonResponse({'suggestions': suggestions[:3]})

def export_pdf(request, history_id):
    history = get_object_or_404(PredictionHistory, id=history_id)
    html = render_to_string('predictor/pdf_report.html', {'history': history})
    
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="HealthScan_Report_{history_id}.pdf"'
    
    pisa_status = pisa.CreatePDF(html, dest=response)
    if pisa_status.err:
        return HttpResponse('Error generating PDF', status=500)
    return response
