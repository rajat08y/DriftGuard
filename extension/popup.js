document.getElementById('scan-btn').addEventListener('click', async () => {
  const statusDiv = document.getElementById('status-div');
  const metricsDiv = document.getElementById('metrics-div');
  const infoMsg = document.getElementById('info-msg');
  const btn = document.getElementById('scan-btn');

  statusDiv.style.display = 'none';
  metricsDiv.style.display = 'none';
  infoMsg.innerText = 'Extracting page text...';
  btn.disabled = true;

  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tab) {
      throw new Error('No active window found.');
    }

    // Execute script to get body text
    const [{ result: pageText }] = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: () => document.body.innerText
    });

    if (!pageText || pageText.trim().length < 20) {
      throw new Error('Insufficient text found on page to analyze.');
    }

    infoMsg.innerText = 'Analyzing with 5-Factor Engine...';

    // POST text to local backend
    const response = await fetch('http://127.0.0.1:8000/analyze-text', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({ text: pageText })
    });

    if (!response.ok) {
      const errText = await response.text();
      throw new Error(`Engine returned error: ${response.status} ${errText}`);
    }

    const data = await response.json();
    
    // Update UI
    const isSlop = data.is_slop;
    statusDiv.innerText = isSlop ? '🚨 DRIFT DETECTED' : '✅ AUTHENTIC';
    statusDiv.className = `status ${isSlop ? 'status-drift' : 'status-clean'}`;
    statusDiv.style.display = 'block';

    document.getElementById('val-comp').innerText = data.compression.toFixed(4);
    document.getElementById('val-entropy').innerText = data.char_entropy.toFixed(4);
    document.getElementById('val-ttr').innerText = data.type_token_ratio.toFixed(4);
    document.getElementById('val-fillers').innerText = data.filler_count;
    
    metricsDiv.style.display = 'block';
    infoMsg.innerText = 'Scan complete.';
  } catch (error) {
    statusDiv.innerText = '❌ ERROR';
    statusDiv.className = 'status status-drift';
    statusDiv.style.display = 'block';
    infoMsg.innerText = error.message;
  } finally {
    btn.disabled = false;
  }
});
