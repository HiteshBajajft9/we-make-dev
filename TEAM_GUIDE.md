# Winter Livability & Flat Finder — Team Guide

**Hackathon:** WeMakeDevs × AWS Winter Hacks  
**Deadline:** Sunday, Dec 20, 2026 @ 11:59 PM IST  
**Deliverables:** GitHub Repo + Write-up + **Demo Video (< 3 minutes)**  
**Budget:** ₹0 out of pocket (using $200 AWS Free Tier credits + free APIs)

---

## 1. What We Are Building (The Pitch)
We are **not** building a generic flat-search portal. We are building a **Winter Livability & Constraint Engine** for people moving to Indian cities for either:
1. **1-Month Winter Stays** (e.g., winter interns) → Scored using **live 14-day forecast + last 30 days** of AQI, fog, and rain.
2. **Long-Term Rent / Buy** → Scored using **3-year historical Nov–Feb winter averages** (PM2.5/AQI, low-visibility fog days, winter rain).

### Why Judges Will Like It
* Solves a real winter problem (smog, fog commutes, asthma/health needs).
* Uses **AWS** meaningfully (DynamoDB, Lambda, Amazon Bedrock / Strands Agents, Amplify).
* Handles messy human requirements by letting **AI read plain sentences** instead of rigid dropdowns.

---

## 2. User Flow
1. User toggles **`1-Month Winter Stay`** or **`Long-Term`** and picks a city (e.g., Delhi-NCR or Bangalore).
2. User fills 2 simple boxes:
   * **About your stay:** e.g., *"Winter intern near Cyber City, asthmatic, would like a metro nearby"*
   * **Strict (Must-haves):** e.g., *"Under ₹20k, hospital nearby"*
3. **No follow-up questions:** Anything the user leaves out isn't filtered on. No budget shows every price; "hospital nearby" without a distance means 3 km.
4. **Results Page:** Shows ranked flats on a map + list with:
   * **Winter Livability Score** (AQI, Fog, Rain breakdown)
   * **Nearby Hospital distance**
   * **1-line AI Trade-off Summary** explaining *why* this flat was picked.

---

## 3. Suggested 3-Person Split (To Avoid Merge Conflicts)

| Role | Owns | Folder |
|---|---|---|
| **Person A: Data & Cloud** | Clean Kaggle CSV (1–2 cities), run one-time enrichment script (Open-Meteo + Overpass API), seed **DynamoDB**, set up AWS IAM/env. | `/data-pipeline` |
| **Person B: Backend & AI** | Build **AWS Lambda** + API Gateway: LLM parser (text to JSON), strict filter + soft scoring logic, AI trade-off generator. | `/backend` |
| **Person C: Frontend & Map** | Build UI (2-box form, results list + **Leaflet** map) and deploy on **AWS Amplify**. | `/frontend` |

---

## 4. Weekend Game Plan
* **Friday:** Lock repo structure. Person A seeds DynamoDB with enriched data. Person B builds & tests the Lambda LLM prompt. Person C builds the UI with mock JSON.
* **Saturday:** Connect Frontend ↔ API Gateway ↔ Lambda ↔ DynamoDB. Get 1 end-to-end flow working cleanly.
* **Sunday Morning:** Polish UI, add 2–3 clickable example prompts for judges, deploy to Amplify.
* **Sunday Evening:** Record a crisp **< 3 min demo video** (show a plain-sentence search + map + AWS architecture). Submit before 11:00 PM IST.
* **Don't Forget:** Everyone must complete the 2-minute **AWS Builder Center student verification** (SheerID).