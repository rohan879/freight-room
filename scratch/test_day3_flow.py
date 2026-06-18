import asyncio
import sys
import os
from datetime import datetime, timezone

# Add parent and backend directories to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../backend")))

from database import SessionLocal
from models import Incident, DisruptionEvent, AffectedParty, RecoveryOption, Participant, Vote, Dissent, Vessel
from main import format_incident_payload

def verify_payload(payload):
    print("\nVerifying formatted incident payload structure:")
    
    # 1. Check incident keys
    incident = payload.get("incident")
    assert incident is not None, "Missing 'incident'"
    assert "id" in incident, "Missing incident 'id'"
    assert "band_room_id" in incident, "Missing incident 'band_room_id'"
    assert "phase" in incident, "Missing incident 'phase'"
    print("✓ Incident structure is valid.")
    
    # 2. Check event keys
    event = payload.get("event")
    assert event is not None, "Missing 'event'"
    for k in ["vessel", "port", "type", "severity", "detected_at"]:
        assert k in event, f"Missing event '{k}'"
    print("✓ Event structure is valid.")
    
    # 3. Check affected parties
    parties = payload.get("affected_parties")
    assert isinstance(parties, list), "Missing or invalid 'affected_parties'"
    if parties:
        for p in parties:
            for k in ["importer_name", "cargo_desc", "inferred", "basis", "source_url"]:
                assert k in p, f"Missing affected_party '{k}'"
        print(f"✓ Affected parties ({len(parties)}) structure is valid.")
    else:
        print("✓ Affected parties is empty (valid).")
        
    # 4. Check options
    options = payload.get("options")
    assert isinstance(options, list), "Missing or invalid 'options'"
    if options:
        for o in options:
            for k in ["id", "proposer", "type", "feasibility", "eta_delta_hours", "cost_delta", "rationale", "source_url"]:
                assert k in o, f"Missing option '{k}'"
        print(f"✓ Options ({len(options)}) structure is valid.")
    else:
        print("✓ Options is empty (valid).")
        
    # 5. Check participants
    participants = payload.get("participants")
    assert isinstance(participants, list), "Missing or invalid 'participants'"
    if participants:
        for p in participants:
            for k in ["role", "framework", "status"]:
                assert k in p, f"Missing participant '{k}'"
        print(f"✓ Participants ({len(participants)}) structure is valid.")
    else:
        print("✓ Participants is empty (valid).")
        
    # 6. Check recommendation
    rec = payload.get("recommendation")
    if rec:
        for k in ["option_id", "proposer", "type", "feasibility", "eta_delta_hours", "cost_delta", "rationale", "source_url"]:
            assert k in rec, f"Missing recommendation '{k}'"
        print("✓ Recommendation structure is valid.")
    else:
        print("✓ Recommendation is null (valid).")
        
    # 7. Check dissent
    dissent = payload.get("dissent")
    if dissent:
        for k in ["objection", "material"]:
            assert k in dissent, f"Missing dissent '{k}'"
        print("✓ Dissent structure is valid.")
    else:
        print("✓ Dissent is null (valid).")

async def test_formatting():
    print("Testing formatting of incident payload directly...")
    
    # Create mock database objects (in-memory test using actual SQLAlchemy model constructor)
    vessel = Vessel(
        mmsi=999999999,
        name="TEST VESSEL",
        type="Cargo",
        last_lat=33.70,
        last_lon=-118.20
    )
    
    event = DisruptionEvent(
        mmsi=999999999,
        port="la_lb",
        type="Anchorage Congestion",
        severity="Medium",
        detected_at=datetime.now(timezone.utc),
        source="test",
        vessel=vessel
    )
    
    party = AffectedParty(
        importer_name="TEST IMPORTER",
        cargo_desc="Electronics",
        inferred=True,
        basis="Manifest matching",
        source="test"
    )
    event.affected_parties = [party]
    
    incident = Incident(
        id=12345,
        band_room_id="test_room_123",
        phase="negotiating",
        event=event
    )
    
    p1 = Participant(role="logistics", framework="LangGraph", status="active")
    p2 = Participant(role="carrier", framework="PydanticAI", status="active")
    incident.participants = [p1, p2]
    
    option = RecoveryOption(
        id=1,
        proposer="carrier",
        type="reroute",
        feasibility="high",
        eta_delta_hours=12.0,
        cost_delta=5000.0,
        rationale="Reroute to Oakland"
    )
    incident.options = [option]
    
    vote = Vote(
        option_id=1,
        confidence=0.9,
        rationale="Oakland is clear"
    )
    incident.votes = [vote]
    
    dissent = Dissent(
        target_option_id=1,
        objection="Oakland port congestion rises",
        material=True
    )
    incident.dissents = [dissent]
    
    # Format and verify
    payload = await format_incident_payload(incident)
    verify_payload(payload)

if __name__ == "__main__":
    try:
        asyncio.run(test_formatting())
        print("\nAll direct formatting logic tests PASSED successfully.")
    except Exception as e:
        print(f"Tests failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
