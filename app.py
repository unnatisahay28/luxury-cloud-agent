import re
import json
import os
from datetime import date, timedelta
import streamlit as st

SAMPLE = "Hi, we are planning Europe in June for 10 days. Family of 4. We want good hotels, maybe Paris and Switzerland. Budget is flexible but don’t want to overpay."
MONTHS = ["January","February","March","April","May","June","July","August","September","October","November","December"]
PLACES = ["Paris","Switzerland","Europe","Italy","London","Dubai","Maldives","Japan","Singapore","Thailand","France","Germany","Austria","Spain","Greece","Bali","New York"]
def pending(x):
    return x if x else "Pending"
def next_business_day(today):
    d=today+timedelta(days=1)
    while d.weekday()>=5: d+=timedelta(days=1)
    return d.isoformat()
def analyze(message,today=None):
    today=today or date.today()
    t=message.lower()
    cities=[p for p in PLACES if p.lower() in t]
    if "Europe" in cities and len(cities)>1: cities.remove("Europe")
    dest=", ".join(cities) or "Pending"
    months=[m for m in MONTHS if m.lower() in t]
    years=re.findall(r"\b20\d{2}\b",t)
    month=", ".join(months) or "Pending"
    m=re.search(r"\b(\d+)\s*(?:days|day)\b",t)
    duration=m.group(1)+" days" if m else "Pending"
    m=re.search(r"\b(?:family|group|party)\s+of\s+(\d+)\b",t)
    if not m: m=re.search(r"\b(\d+)\s*(?:people|persons|travelers|travellers|adults|passengers)\b",t)
    passengers=m.group(1) if m else "Pending"
    budget_match=re.search(r"(?:₹|\\$|£|€)\s?[\d,.]+(?:\s?(?:lakh|lakhs|k|thousand|million))?",message)
    budget=budget_match.group(0) if budget_match else ("Flexible; amount not specified" if "flexible" in t else "Pending")
    hotel=next((x for x in ["five-star","5-star","four-star","4-star","boutique","luxury hotel","good hotels"] if x in t),"Pending")
    luxury=any(x in t for x in ["luxury","five-star","5-star","private jet","exclusive","premium","good hotels"])
    ready=any(x in t for x in ["ready to pay","ready to book","make payment","send final invoice"])
    complaint=any(x in t for x in ["complaint","refund","terrible","disappointed"])
    complex_case=any(x in t for x in ["private jet","private villa","ultra-luxury","multi-country complex"])
    human=any(x in t for x in ["speak to a human","senior advisor","talk to an advisor"])
    urgent=any(x in t for x in ["urgent","asap","immediately","tomorrow"])
    trip="Family leisure" if "family" in t else "Pending"
    missing=[]
    if not cities: missing.append("Destination")
    if not months: missing.append("Travel month")
    if not years: missing.append("Travel year and exact dates")
    if not m: missing.append("Passenger count")
    if budget=="Pending" or "not specified" in budget: missing.append("Approximate total budget")
    if hotel=="Pending" or hotel=="good hotels": missing.append("Hotel category")
    if "family" in t: missing.append("Children's ages, if applicable")
    missing.append("Departure city")
    questions=[]
    if not years or not months: questions.append("What are your preferred travel dates, including the year?")
    if not cities: questions.append("Which destinations would you like to visit?")
    if not m: questions.append("How many people will be traveling, and what are their ages?")
    elif "family" in t: questions.append("What are the ages of the travelers, especially any children?")
    if budget=="Pending" or "not specified" in budget: questions.append("What approximate total budget would you like us to work within?")
    if hotel=="Pending" or hotel=="good hotels": questions.append("Do you prefer premium four-star, five-star, or boutique hotels?")
    questions.append("Which city will you be departing from?")
    questions.append("Would you prefer a relaxed itinerary or a more activity-filled trip?")
    questions=questions[:5]
    score=(15 if cities and months else 5 if cities or months else 0)+(20 if budget_match else 12 if "flexible" in t else 0)+(15 if luxury else 0)+(20 if ready else 5 if months else 0)+(10 if len(t.split())>8 else 5)
    score=min(score,100)
    handoff=ready or complaint or complex_case or human
    reason="Escalate: "+(", ".join(x for x,b in [("client is ready to pay",ready),("client expressed dissatisfaction",complaint),("complex or ultra-luxury request",complex_case),("human advisor requested",human)] if b) or "Continue qualification; no mandatory escalation detected.")
    crm={"Lead name":"Pending","Destination":dest,"Travel dates":pending(month+" "+years[0] if months and years else None),"Trip duration":duration,"Number of passengers":passengers,"Budget":budget,"Hotel preference":hotel,"Lead score":score,"Follow-up date":next_business_day(today),"Assigned salesperson":"Unassigned","Status":"New - Qualification in progress"}
    qualification={"Destination intent":dest,"Travel month":month,"Family size":passengers,"Trip type":trip,"Luxury intent":"Indicated" if luxury else "Not established","Budget clarity":"Specific amount mentioned; scope to confirm" if budget_match else budget,"Urgency level":"High" if urgent or ready else "Medium" if months else "Low / not established","Missing information":list(dict.fromkeys(missing))}
    reply="Hi! Thank you for reaching out to Luxury Cloud. "+(f"{dest} would make a wonderful destination for your trip. " if cities else "We would love to help plan your holiday. ")+"We’d be delighted to curate a personalized itinerary with exceptional experiences and excellent value. "+" ".join(questions[:3])+" Our travel advisor can then recommend the most suitable options."
    return {"qualification":qualification,"questions":questions,"crm":crm,"reply":reply,"handoff":handoff,"reason":reason,"next_action":"Send the draft after review and confirm the missing details before preparing a tailored itinerary."}

st.set_page_config(page_title="Luxury Cloud Agent",page_icon="✈️",layout="wide")
st.title("✈️ Luxury Cloud | Travel Sales Agent")
st.caption("Qualify WhatsApp inquiries · Prepare CRM · Draft client replies")
mode=st.sidebar.radio("Agent mode",["Demo (no API key)","AI agent (OpenAI API)"])
st.sidebar.caption("Demo mode uses local rules and supports a limited destination list. AI mode uses the language model. Neither mode sends messages or changes an external CRM.")
msg=st.text_area("WhatsApp inquiry",value=SAMPLE,height=130)
if st.button("Analyze lead",type="primary"):
    if not msg.strip(): st.warning("Enter an inquiry.")
    elif mode=="Demo (no API key)":
        st.session_state["result"]=analyze(msg)
    else:
        key=st.sidebar.text_input("OpenAI API key",type="password") if False else os.getenv("OPENAI_API_KEY")
        if not key:
            st.error("Set OPENAI_API_KEY in your terminal, or use demo mode.")
        else:
            try:
                from openai import OpenAI
                schema={"type":"object","properties":{"qualification":{"type":"object","additionalProperties":{"anyOf":[{"type":"string"},{"type":"array","items":{"type":"string"}}]}},"questions":{"type":"array","items":{"type":"string"}},"crm":{"type":"object","additionalProperties":{"anyOf":[{"type":"string"},{"type":"integer"}]}},"reply":{"type":"string"},"handoff":{"type":"boolean"},"reason":{"type":"string"},"next_action":{"type":"string"}},"required":["qualification","questions","crm","reply","handoff","reason","next_action"],"additionalProperties":False}
                r=OpenAI(api_key=key).responses.create(model="gpt-4.1-mini",input=[{"role":"system","content":"You are a luxury travel sales agent. Return JSON with qualification, questions, crm, reply, handoff, reason, next_action. Qualification must include destination intent, travel month, family size, trip type, luxury intent, budget clarity, urgency level, missing information. CRM must include lead name, destination, travel dates, number of passengers, budget, hotel preference, lead score (0-100), follow-up date, assigned salesperson, status. Ask 3-5 questions. Never invent missing information; use Pending. Escalate when client requests human, is ready to pay, has a complaint, or requests complex or ultra-luxury arrangements. Draft only. Current date: "+date.today().isoformat()},{"role":"user","content":msg}],text={"format":{"type":"json_schema","name":"lead","strict":True,"schema":schema}})
                data=json.loads(r.output_text)
                if not isinstance(data.get("crm"),dict) or not isinstance(data.get("questions"),list): raise ValueError("Invalid AI output")
                st.session_state["result"]=data
            except Exception as e: st.error(str(e))
if "result" in st.session_state:
    r=st.session_state["result"]
    st.subheader("A. Lead qualification")
    st.json(r["qualification"])
    st.subheader("B. Follow-up questions")
    for i,q in enumerate(r["questions"],1): st.write(f"{i}. {q}")
    st.subheader("C. CRM fields")
    st.json(r["crm"])
    st.download_button("Download CRM JSON",json.dumps(r["crm"],indent=2),"lead.json","application/json")
    st.subheader("D. Client reply")
    st.info(r["reply"])
    st.subheader("E. Human handoff")
    if r["handoff"]: st.warning(r["reason"])
    else: st.success(r["reason"])
    st.subheader("Recommended next action")
    st.write(r["next_action"])
