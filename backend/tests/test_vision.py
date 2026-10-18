import pytest
from app.services.vision import (
    classify_detections,
    boxes_are_near_or_overlapping,
    is_missing_ppe_class,
    is_ppe_item,
)

def test_missing_ppe_class_detection():
    assert is_missing_ppe_class("no_helmet") is True
    assert is_missing_ppe_class("missing_vest") is True
    assert is_missing_ppe_class("without_gloves") is True
    assert is_missing_ppe_class("helmet") is False
    assert is_missing_ppe_class("vest") is False

def test_is_ppe_item():
    assert is_ppe_item("hard_hat") is True
    assert is_ppe_item("safety_boot") is True
    assert is_ppe_item("goggles") is True
    assert is_ppe_item("person") is False
    assert is_ppe_item("truck") is False

def test_classify_detections_missing_helmet():
    fake_detections = [
        {
            "class_name": "no_helmet",
            "confidence": 0.85,
            "box": [100.0, 100.0, 200.0, 200.0],
            "is_missing_ppe": True,
        }
    ]
    hazards, incidents = classify_detections(fake_detections, project_id=1, existing_open_titles=set())

    assert len(hazards) == 1
    assert hazards[0]["title"] == "Worker without helmet"
    assert hazards[0]["category"] == "PPE"
    assert hazards[0]["severity"] == 4
    assert hazards[0]["likelihood"] == 4
    assert hazards[0]["hazard_score"] == 16

    # Missing helmet must create a PPE Violation incident
    assert len(incidents) == 1
    assert incidents[0]["incident_type"] == "PPE Violation"
    assert incidents[0]["severity"] == "High"

def test_classify_detections_pedestrian_vehicle_conflict():
    fake_detections = [
        {
            "class_name": "person",
            "confidence": 0.75,
            "box": [100.0, 100.0, 150.0, 200.0],
            "is_missing_ppe": False,
        },
        {
            "class_name": "truck",
            "confidence": 0.80,
            "box": [160.0, 90.0, 300.0, 220.0],
            "is_missing_ppe": False,
        }
    ]
    hazards, incidents = classify_detections(fake_detections, project_id=1, existing_open_titles=set())

    assert len(hazards) == 1
    assert hazards[0]["title"] == "Pedestrian-vehicle conflict"
    assert hazards[0]["category"] == "Equipment"
    assert len(incidents) == 0

def test_classify_detections_deduplication():
    fake_detections = [
        {
            "class_name": "no_helmet",
            "confidence": 0.90,
            "box": [100.0, 100.0, 200.0, 200.0],
            "is_missing_ppe": True,
        }
    ]
    existing = {"Worker without helmet"}
    hazards, incidents = classify_detections(fake_detections, project_id=1, existing_open_titles=existing)

    # Hazard is already open, so no duplicate hazard is created
    assert len(hazards) == 0
    # But incident report is still triggered for the physical violation
    assert len(incidents) == 1

def test_dynamic_class_classification():
    from app.services.vision import classify_class_name
    # Missing PPE
    assert classify_class_name("NO-Hardhat") == "ppe_missing"
    assert classify_class_name("no-safety vest") == "ppe_missing"
    assert classify_class_name("without_gloves") == "ppe_missing"
    assert classify_class_name("missing_mask") == "ppe_missing"

    # PPE worn
    assert classify_class_name("Hardhat") == "ppe_worn"
    assert classify_class_name("Safety Vest") == "ppe_worn"
    assert classify_class_name("Gloves") == "ppe_worn"
    assert classify_class_name("Mask") == "ppe_worn"
    assert classify_class_name("safety_boot") == "ppe_worn"

    # Person
    assert classify_class_name("Person") == "person"
    assert classify_class_name("worker") == "person"

    # Vehicles & Machinery
    assert classify_class_name("Excavator") == "vehicle"
    assert classify_class_name("dump truck") == "vehicle"
    assert classify_class_name("wheel loader") == "vehicle"
    assert classify_class_name("truck") == "vehicle"
    assert classify_class_name("sedan") == "vehicle"

    # Other
    assert classify_class_name("Ladder") == "other"
    assert classify_class_name("Safety Cone") == "other"

def test_compliance_calculation():
    from app.services.vision import calculate_compliance
    # Both zero -> None
    assert calculate_compliance(0, 0) is None
    # 8 worn, 2 missing -> 80.0%
    assert calculate_compliance(8, 2) == 80.0
    # 10 worn, 0 missing -> 100.0%
    assert calculate_compliance(10, 0) == 100.0
    # 0 worn, 4 missing -> 0.0%
    assert calculate_compliance(0, 4) == 0.0

def test_risk_level_determination():
    from app.services.vision import determine_risk_level
    # Any missing helmet -> High regardless of compliance
    assert determine_risk_level(compliance=90.0, has_missing_helmet=True, missing_count=1) == "High"
    # Compliance < 60% -> High
    assert determine_risk_level(compliance=55.0, has_missing_helmet=False, missing_count=2) == "High"
    # Compliance < 85% -> Moderate
    assert determine_risk_level(compliance=75.0, has_missing_helmet=False, missing_count=2) == "Moderate"
    # Any missing PPE -> Moderate even if compliance 88%
    assert determine_risk_level(compliance=88.0, has_missing_helmet=False, missing_count=1) == "Moderate"
    # High compliance, 0 missing -> Low
    assert determine_risk_level(compliance=100.0, has_missing_helmet=False, missing_count=0) == "Low"
    assert determine_risk_level(compliance=None, has_missing_helmet=False, missing_count=0) == "Low"

def test_actionable_recommendations():
    from app.services.vision import generate_recommendations
    violations = [
        {"type": "NO-Hardhat", "count": 1},
        {"type": "NO-Safety Vest", "count": 2}
    ]
    recs = generate_recommendations(violations, has_conflict=True)
    assert len(recs) == 3
    assert any("helmets are worn" in r for r in recs)
    assert any("reflective safety vests" in r for r in recs)
    assert any("jersey barriers" in r for r in recs)

def test_dataset_classes_hazard_creation():
    fake_detections = [
        {"class_name": "NO-Hardhat", "confidence": 0.88, "bbox": [10.0, 10.0, 50.0, 50.0], "kind": "ppe_missing"},
        {"class_name": "NO-Safety Vest", "confidence": 0.75, "bbox": [10.0, 50.0, 50.0, 100.0], "kind": "ppe_missing"},
        {"class_name": "Hardhat", "confidence": 0.92, "bbox": [100.0, 10.0, 150.0, 50.0], "kind": "ppe_worn"}
    ]
    hazards, incidents = classify_detections(fake_detections, project_id=1, existing_open_titles=set())

    titles = {h["title"] for h in hazards}
    assert "Worker without helmet" in titles
    assert "Worker without high-visibility vest" in titles
    assert len(incidents) == 1
    assert incidents[0]["incident_type"] == "PPE Violation"

def test_per_person_assignment_logic():
    from app.services.vision import _compute_per_person_compliance

    known_classes = ["Hardhat", "NO-Hardhat", "Safety Vest", "NO-Safety Vest", "Gloves", "Person"]

    # 1. Compliant Worker (Normal size: 200px tall)
    person_box_1 = [100.0, 100.0, 200.0, 300.0]
    detections_1 = [
        {"class_name": "Hardhat", "confidence": 0.85, "bbox": [130.0, 110.0, 170.0, 140.0], "kind": "ppe_worn"},
        {"class_name": "Safety Vest", "confidence": 0.90, "bbox": [120.0, 160.0, 180.0, 230.0], "kind": "ppe_worn"}
    ]
    persons_1 = _compute_per_person_compliance([person_box_1], detections_1, known_classes)
    assert len(persons_1) == 1
    p1 = persons_1[0]
    assert p1["id"] == 1
    assert p1["helmet"] == "worn"
    assert p1["vest"] == "worn"
    assert p1["gloves"] == "unknown"
    assert p1["compliant"] is True
    assert len(p1["violations"]) == 0

    # 2. Worker with Violations
    person_box_2 = [300.0, 100.0, 400.0, 300.0]
    detections_2 = [
        {"class_name": "NO-Hardhat", "confidence": 0.78, "bbox": [330.0, 110.0, 370.0, 140.0], "kind": "ppe_missing"},
        {"class_name": "NO-Safety Vest", "confidence": 0.82, "bbox": [320.0, 160.0, 380.0, 230.0], "kind": "ppe_missing"}
    ]
    persons_2 = _compute_per_person_compliance([person_box_2], detections_2, known_classes)
    assert len(persons_2) == 1
    p2 = persons_2[0]
    assert p2["helmet"] == "missing"
    assert p2["vest"] == "missing"
    assert p2["compliant"] is False
    assert "Missing Hardhat" in p2["violations"]
    assert "Missing Safety Vest" in p2["violations"]

    # 3. Tiny Worker (< 80px tall) -> Unknown to prevent false violations
    tiny_person_box = [500.0, 100.0, 540.0, 160.0] # height = 60px < 80px
    persons_3 = _compute_per_person_compliance([tiny_person_box], [], known_classes)
    assert len(persons_3) == 1
    p3 = persons_3[0]
    assert p3["helmet"] == "unknown"
    assert p3["vest"] == "unknown"
    assert p3["gloves"] == "unknown"
    assert p3["compliant"] is True


