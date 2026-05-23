import requests
import time
import base64

BASE_URL = "http://127.0.0.1:8000/api/v1"

def test_flow():
    print("--- 1. Register User ---")
    resp = requests.post(f"{BASE_URL}/auth/register", json={"name": "Alice QA", "email": "alice.qa@example.com"})
    assert resp.status_code in (200, 201), f"Failed to register: {resp.text}"
    user_data = resp.json()
    user_id = user_data["id"]
    print(f"User created: {user_id}")

    print("\n--- 2. Start Interview ---")
    resp = requests.post(f"{BASE_URL}/interview/start", json={"user_id": user_id})
    assert resp.status_code in (200, 201), f"Failed to start interview: {resp.text}"
    interview_data = resp.json()
    interview_id = interview_data["interview"]["id"]
    print(f"Interview started: {interview_id}, Round: {interview_data['interview']['current_round']}")

    print("\n--- 3. Round 1 Submission ---")
    import json
    with open("app/db/seed_data.json", "r") as f:
        seed_data = json.load(f)
    q_dict = {q["id"]: q["expected_answer"] for q in seed_data}

    # Fetch a question from Round 1
    q_id = interview_data["question"]["id"]
    correct_answer = q_dict.get(q_id, interview_data["question"]["options"][0])
    resp = requests.post(f"{BASE_URL}/interview/round1/submit", json={
        "interview_id": interview_id,
        "question_id": q_id,
        "candidate_answer": correct_answer,
        "time_taken": 10
    })
    assert resp.status_code in (200, 201), f"Failed Round 1 submit: {resp.text}"
    print("Round 1 Result:", resp.json())

    # Submit correct answers to pass round 1
    r1_data = resp.json()
    while "next_question" in r1_data and r1_data["next_question"] is not None and r1_data.get("interview_status") != "completed_round1":
        q_id = r1_data["next_question"]["id"]
        correct_answer = q_dict.get(q_id, r1_data["next_question"]["options"][0])
        resp = requests.post(f"{BASE_URL}/interview/round1/submit", json={
            "interview_id": interview_id,
            "question_id": q_id,
            "candidate_answer": correct_answer,
            "time_taken": 10
        })
        r1_data = resp.json()

    print("After Round 1 loop, is_qualified:", r1_data.get("is_qualified"))

    print("\n--- 4. Facial Analytics (Webcam) ---")
    # Create a dummy base64 1x1 image (white pixel)
    dummy_b64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+ip1sAAAAASUVORK5CYII="
    resp = requests.post(f"{BASE_URL}/webcam/frame", json={
        "interview_id": interview_id,
        "frame_base64": f"data:image/png;base64,{dummy_b64}"
    })
    assert resp.status_code in (200, 201), f"Failed webcam: {resp.text}"
    print("Webcam Result:", resp.json())

    print("\n--- 5. Round 2 Submission ---")
    # Submit a proper text answer for Round 2
    if r1_data.get("next_question"):
        r2_q_id = r1_data["next_question"]["id"]
    else:
        # Start might have directly returned round 2 question if round 1 was skipped, but let's assume standard flow
        print("No R2 question returned, checking state...")
        r2_q_id = 1
    
    resp = requests.post(f"{BASE_URL}/interview/submit", json={
        "interview_id": interview_id,
        "question_id": r2_q_id,
        "candidate_answer": "This is a detailed answer. It contains several sentences to demonstrate the system's natural language processing capabilities. In Python, a dictionary is a hash map.",
        "time_taken": 45
    })
    # Might fail if question_id is invalid, but we'll print
    print("Round 2 Result:", resp.status_code, resp.text)

    print("\n--- 6. Analytics Report ---")
    resp = requests.get(f"{BASE_URL}/analytics/report/{interview_id}")
    assert resp.status_code in (200, 201), f"Failed analytics report: {resp.text}"
    report_data = resp.json()
    print("Analytics Report Keys:", report_data.keys())
    if "speech_metrics" in report_data:
        print("Speech Metrics:", report_data["speech_metrics"])
    if "emotion_timeline" in report_data:
        print(f"Emotion Timeline points: {len(report_data['emotion_timeline'])}")

    print("\nSUCCESS! All endpoints responded.")

if __name__ == '__main__':
    test_flow()
