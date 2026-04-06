document.addEventListener('DOMContentLoaded', function() {
    // Elements
    const userText = document.getElementById('userText');
    const symptomSearch = document.getElementById('symptomSearch');
    const searchSuggestions = document.getElementById('searchSuggestions');
    const selectedSymptomChips = document.getElementById('selectedSymptomChips');
    const predictBtn = document.getElementById('predictBtn');
    const clearBtn = document.getElementById('clearBtn');
    const loader = document.getElementById('loader');
    const resultsCard = document.getElementById('resultsCard');
    const resultContent = document.getElementById('resultContent');
    const assistantPanel = document.getElementById('assistantPanel');
    const assistantOptions = document.getElementById('assistantOptions');
    const refineBtn = document.getElementById('refineBtn');
    const exportBtn = document.getElementById('exportBtn');
    const openSidebar = document.getElementById('openSidebar');
    const closeSidebar = document.getElementById('closeSidebar');
    const historySidebar = document.getElementById('historySidebar');

    // Registry (Hidden in HTML)
    const symptomRegistry = Array.from(document.querySelectorAll('#symptomRegistry span')).map(el => ({
        id: el.getAttribute('data-id'),
        name: el.textContent,
        searchName: el.getAttribute('data-name')
    }));

    let selectedSymptomIds = new Set();
    let currentHistoryId = null;
    let predictionChart = null;

    // --- Sidebar ---
    openSidebar.addEventListener('click', () => historySidebar.classList.add('active'));
    closeSidebar.addEventListener('click', () => historySidebar.classList.remove('active'));

    // --- Search & Chips Logic ---
    symptomSearch.addEventListener('input', function() {
        const query = this.value.toLowerCase().trim();
        if (query.length < 2) {
            searchSuggestions.style.display = 'none';
            return;
        }

        const matches = symptomRegistry.filter(s => 
            s.searchName.includes(query) && !selectedSymptomIds.has(s.id)
        ).slice(0, 8);

        if (matches.length > 0) {
            searchSuggestions.innerHTML = matches.map(m => `
                <div class="suggestion-item" data-id="${m.id}" data-name="${m.name}">${m.name}</div>
            `).join('');
            searchSuggestions.style.display = 'block';
        } else {
            searchSuggestions.style.display = 'none';
        }
    });

    searchSuggestions.addEventListener('click', function(e) {
        const item = e.target.closest('.suggestion-item');
        if (item) {
            addSymptomChip(item.getAttribute('data-id'), item.getAttribute('data-name'));
            symptomSearch.value = '';
            searchSuggestions.style.display = 'none';
        }
    });

    // Close suggestions on outside click
    document.addEventListener('click', (e) => {
        if (!symptomSearch.contains(e.target)) searchSuggestions.style.display = 'none';
    });

    // --- NLP Text Input Logic ---
    let nlpTimeout;
    userText.addEventListener('input', function() {
        clearTimeout(nlpTimeout);
        nlpTimeout = setTimeout(() => {
            const text = this.value.toLowerCase();
            symptomRegistry.forEach(s => {
                const cleanName = s.searchName.replace(/_/g, ' ');
                if (text.includes(cleanName) && !selectedSymptomIds.has(s.id)) {
                    addSymptomChip(s.id, s.name);
                }
            });
        }, 800); // Wait for pause in typing
    });

    // --- Voice Logic ---
    const voiceBtn = document.getElementById('startVoice');
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    const recognition = SpeechRecognition ? new SpeechRecognition() : null;

    if (recognition) {
        recognition.lang = 'en-US';
        voiceBtn.addEventListener('click', () => {
            if (voiceBtn.classList.contains('recording')) {
                recognition.stop();
            } else {
                recognition.start();
            }
        });
        recognition.onstart = () => voiceBtn.classList.add('recording');
        recognition.onend = () => voiceBtn.classList.remove('recording');
        recognition.onresult = (event) => {
            const transcript = event.results[0][0].transcript;
            userText.value += (userText.value ? ' ' : '') + transcript;
            userText.dispatchEvent(new Event('input'));
        };
    }

    // --- Chip Management ---
    function addSymptomChip(id, name) {
        if (selectedSymptomIds.has(id)) return;
        selectedSymptomIds.add(id);

        const chip = document.createElement('span');
        chip.className = 'chip animate-fade-in';
        chip.setAttribute('data-id', id);
        chip.innerHTML = `${name} <i class="fas fa-times-circle chip-remove" data-id="${id}"></i>`;
        selectedSymptomChips.appendChild(chip);

        chip.querySelector('.chip-remove').addEventListener('click', function() {
            const sid = this.getAttribute('data-id');
            selectedSymptomIds.delete(sid);
            chip.remove();
        });
    }

    clearBtn.addEventListener('click', () => {
        selectedSymptomIds.clear();
        selectedSymptomChips.innerHTML = '';
        userText.value = '';
        resultsCard.style.display = 'none';
        assistantPanel.style.display = 'none';
    });

    // --- API & Results ---
    predictBtn.addEventListener('click', () => {
        if (selectedSymptomIds.size === 0) {
            alert('Please select or type at least one symptom first.');
            return;
        }

        const formData = new FormData();
        selectedSymptomIds.forEach(id => formData.append('symptoms[]', id));
        formData.append('csrfmiddlewaretoken', getCookie('csrftoken'));

        resultsCard.style.display = 'block';
        loader.style.display = 'block';
        resultContent.style.display = 'none';
        assistantPanel.style.display = 'none';

        // Scroll to results on small screens
        if (window.innerWidth < 1100) {
            resultsCard.scrollIntoView({ behavior: 'smooth' });
        }

        fetch('/predict/', {
            method: 'POST',
            body: formData,
            headers: { 'X-CSRFToken': getCookie('csrftoken') }
        })
        .then(res => res.json())
        .then(data => {
            loader.style.display = 'none';
            if (data.error) {
                alert(data.error);
                return;
            }
            displayResults(data);
            fetchFollowUps();
        })
        .catch(err => {
            loader.style.display = 'none';
            alert('System busy. Please try again.');
            console.error(err);
        });
    });

    function displayResults(data) {
        currentHistoryId = data.history_id;
        document.getElementById('predictedDisease').textContent = data.prediction;
        document.getElementById('probBadge').textContent = `${data.confidence_level} Confidence (${data.confidence}%)`;
        
        const riskBadge = document.getElementById('riskBadge');
        riskBadge.textContent = data.risk;
        riskBadge.className = `m-value risk-badge risk-${data.risk}`;

        document.getElementById('emergencyAlert').style.display = data.is_emergency ? 'flex' : 'none';
        document.getElementById('adviceText').textContent = data.advice || 'Follow clinical guidance and monitor your vitals.';

        const xaiExplanations = document.getElementById('xaiExplanations');
        xaiExplanations.innerHTML = data.explanation.map(exp => `<span class="xai-chip-large">${exp}</span>`).join('');

        renderChart(data.top_3);
        resultContent.style.display = 'block';
    }

    function renderChart(topResults) {
        const ctx = document.getElementById('predictionChart').getContext('2d');
        if (predictionChart) predictionChart.destroy();

        predictionChart = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: topResults.map(r => r.disease),
                datasets: [{
                    data: topResults.map(r => r.probability),
                    backgroundColor: ['#6366f1', 'rgba(99, 102, 241, 0.4)', 'rgba(99, 102, 241, 0.1)'],
                    borderRadius: 12
                }]
            },
            options: {
                indexAxis: 'y',
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: { 
                    x: { max: 100, grid: { display: false }, ticks: { color: '#94a3b8' } },
                    y: { grid: { display: false }, ticks: { color: '#f1f5f9' } }
                }
            }
        });
    }

    function fetchFollowUps() {
        let url = '/follow-up/?';
        selectedSymptomIds.forEach(id => url += `symptoms[]=${id}&`);

        fetch(url)
        .then(res => res.json())
        .then(data => {
            if (data.suggestions && data.suggestions.length > 0) {
                const unselected = data.suggestions.filter(s => !selectedSymptomIds.has(s.id));
                if (unselected.length > 0) {
                    assistantOptions.innerHTML = unselected.map(s => `
                        <label class="checkbox-container-inline">
                            <input type="checkbox" class="follow-up-check" value="${s.id}" data-name="${s.name}">
                            <span class="inline-label">${s.name}</span>
                        </label>
                    `).join('');
                    assistantPanel.style.display = 'block';
                }
            }
        });
    }

    refineBtn.addEventListener('click', () => {
        const checks = document.querySelectorAll('.follow-up-check:checked');
        checks.forEach(c => addSymptomChip(c.value, c.getAttribute('data-name')));
        predictBtn.click();
    });

    exportBtn.addEventListener('click', () => {
        if (currentHistoryId) window.location.href = `/export/${currentHistoryId}/`;
    });

    function getCookie(name) {
        let cookieValue = null;
        if (document.cookie && document.cookie !== '') {
            const cookies = document.cookie.split(';');
            for (let i = 0; i < cookies.length; i++) {
                const cookie = cookies[i].trim();
                if (cookie.substring(0, name.length + 1) === (name + '=')) {
                    cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                    break;
                }
            }
        }
        return cookieValue;
    }
});
