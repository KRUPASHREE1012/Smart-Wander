# 🌏 Smart Wander – AI-Powered Itinerary Builder

Smart Wander is a personalized travel planning assistant built with Streamlit. It combines language translation, itinerary generation, and real-time travel intelligence to help you explore Karnataka stress-free!

---

## ✨ Features

- 🧭 **Itinerary Generator**  
  Generate day-wise itineraries based on mood, destination, and travel dates.

- 🍽️ **Nearby Restaurant Finder**  
  Uses Google Places API to suggest food options near you.

- 🏨 **Stay Recommendations**  
  Find top hotels with links using live Google Maps data.

- 🌦️ **Weather-Aware Planning**  
  Forecast integrated directly into your travel plan.

- 💬 **Kannada Translator + Text-to-Speech**  
  Converts English phrases into Kannada text + audio using `gTTS`.

- 🔐 **User Auth**  
  Simple signup/login using MongoDB with hashed password storage.

- 📄 **PDF Export**  
  Download a neat, printable itinerary in one click.

---

## 📸 Screenshots

### 🔐 Login Page
![Login Page](frontend_images/login_ui.png)

### 📊 Dashboard
![Dashboard](frontend_images/dashboard_ui.png)

### 🌐 Translator (English to Kannada)
![Translator](frontend_images/translator_ui.png)

### 🧳 Generated Itinerary
![Itinerary Result](frontend_images/itinerary_result.png)

### 🧳 Stay Recommendation
![Stay recommendation](frontend_images/stay_recommendation.png)



---

## ⚙️ Tech Stack

- **Frontend/UI**: Streamlit, HTML/CSS
- **Backend**: Cohere LLMs, MongoDB Atlas, REST APIs
- **APIs Used**:
  - Google Places API
  - OpenWeatherMap API
  - Cohere Chat API
  - gTTS (Google Text-to-Speech)
  - Translate module

---

## 🚀 Run Locally

```bash
git clone https://github.com/<your-username>/smart-wander.git
cd smart-wander
pip install -r requirements.txt
streamlit run app/main.py
```

---

## 🌐 Deploy on Streamlit Cloud

1. Push this repo to GitHub
2. Visit [https://streamlit.io/cloud](https://streamlit.io/cloud)
3. Connect GitHub and select `app/main.py` as the main file

---

## 💡 Future Ideas

- Budget tracking
- Multi-language support
- Integration with IRCTC or travel APIs

---

## 🤝 Author

Built by **Krupa Shree** — AI + Travel + UX 👩‍💻  
Feel free to ⭐ the repo and share your feedback!
