from django.urls import path
from . import views

app_name = 'predictor'

urlpatterns = [
    path('', views.index, name='index'),
    path('predict/', views.predict, name='predict'),
    path('follow-up/', views.get_follow_up, name='follow_up'),
    path('export/<int:history_id>/', views.export_pdf, name='export_pdf'),
]
