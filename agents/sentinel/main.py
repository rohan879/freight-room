import os
import sys
import json
import asyncio
from dotenv import load_dotenv

# Set Selector event loop policy on Windows to avoid TLS timeout bugs
if sys.platform.startswith("win"):
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass

# Ensure backend and agents directories are in sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../backend")))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# Load environment variables
load_dotenv(dotenv_path=os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.env")))

# We must adjust openai env variables if we use AIMLAPI as a routing partner
aiml_key = os.getenv("AIMLAPI_KEY")
if aiml_key and not os.getenv("OPENAI_API_KEY"):
    os.environ["OPENAI_API_KEY"] = aiml_key
    os.environ["OPENAI_BASE_URL"] = "https://api.aimlapi.com/v1"
    print("[Sentinel] Configured LangChain to use AIMLAPI endpoint as OpenAI fallback.")

from sqlalchemy import select  # noqa: E402
from database import SessionLocal  # noqa: E402
from redis_client import get_redis_client  # noqa: E402
from affected_party_resolver import resolve_affected_parties  # noqa: E402
from models import Incident, Participant, AffectedParty, RecoveryOption, Dissent, Vote, Decision  # noqa: E402
from events import publish_room_event  # noqa: E402

from band_lib import BandAgent  # noqa: E402
from band.adapters import LangGraphAdapter  # noqa: E402
from langchain_openai import ChatOpenAI  # noqa: E402
from langgraph.checkpoint.memory import InMemorySaver  # noqa: E402

import registry  # noqa: E402
import protocol  # noqa: E402

async def run_evaluation_pipeline(incident_id, room_id, sentinel_agent, redis_client):
    try:
        print(f"[Sentinel Pipeline] Beginning evaluation for Incident #{incident_id}")
        
        # 1. Transition phase to 'evaluating'
        async with SessionLocal() as session:
            stmt = select(Incident).where(Incident.id == incident_id)
            res = await session.execute(stmt)
            incident = res.scalar_one_or_none()
            if not incident:
                print(f"[Sentinel Pipeline] Incident #{incident_id} not found.")
                return
                
            incident.phase = "evaluating"
            await session.commit()
            print(f"[Sentinel Pipeline] Advanced Incident #{incident_id} to evaluating.")
            
            # Publish phase_change event using publish_room_event
            from datetime import datetime, timezone
            await publish_room_event(
                kind="phase_change",
                room_id=room_id,
                ts=datetime.now(timezone.utc),
                payload={
                    "phase": "evaluating",
                    "old_phase": "options_collected",
                    "new_phase": "evaluating"
                },
                redis_client=redis_client
            )
            
            # Send room message
            await sentinel_agent.send(room_id, "Evaluation pipeline initialized. Analyzing viability of collected options and tallying votes.")

        # 2. Tally/quorum voting - option (b) Sentinel tallies
        async with SessionLocal() as session:
            from sqlalchemy.orm import selectinload
            
            stmt = (
                select(Incident)
                .options(selectinload(Incident.options))
                .where(Incident.id == incident_id)
            )
            res = await session.execute(stmt)
            incident = res.scalar_one_or_none()
            
            if not incident or not incident.options:
                print(f"[Sentinel Pipeline] No options found for Incident #{incident_id}")
                await sentinel_agent.send(room_id, "No recovery options collected to evaluate. Advancing phase to awaiting_approval.")
                incident.phase = "awaiting_approval"
                await session.commit()
                return

            print(f"[Sentinel Pipeline] Found {len(incident.options)} options to evaluate.")
            
            # Write synthetic Vote rows for each option for the 5 roles
            roles = ["logistics", "carrier", "finance", "procurement", "customer_impact"]
            scores = {}  # option_id -> total_confidence
            
            for opt in incident.options:
                opt_id = opt.id
                scores[opt_id] = 0.0
                
                # Confidence values per role
                for role in roles:
                    confidence = 0.5  # default
                    rationale = f"Synthetic Day 3 evaluation for {role} based on option features."
                    
                    if role == "logistics":
                        feas = opt.feasibility.lower() if opt.feasibility else "medium"
                        confidence = 1.0 if feas == "high" else (0.6 if feas == "medium" else 0.2)
                        if opt.eta_delta_hours and opt.eta_delta_hours > 48:
                            confidence = max(0.1, confidence - 0.2)
                            rationale = f"Logistics prefers {feas} feasibility, but notes significant delay of {opt.eta_delta_hours}h."
                        else:
                            rationale = f"Logistics supports option with {feas} feasibility."
                            
                    elif role == "carrier":
                        feas = opt.feasibility.lower() if opt.feasibility else "medium"
                        confidence = 1.0 if feas == "high" else (0.6 if feas == "medium" else 0.3)
                        if opt.risk and len(opt.risk) > 10:
                            confidence = max(0.1, confidence - 0.2)
                            rationale = f"Carrier supports option but is cautious about stated risks: {opt.risk}."
                        else:
                            rationale = f"Carrier supports option with {feas} feasibility."
                            
                    elif role == "finance":
                        cost = float(opt.cost_delta) if opt.cost_delta else 0.0
                        if cost <= 0.0:
                            confidence = 1.0
                            rationale = "Finance strongly supports this option as it introduces no additional cost exposure."
                        else:
                            confidence = max(0.1, 1.0 - (cost / 10000.0))
                            rationale = f"Finance confidence adjusted based on cost delta of ${cost:.2f}."
                            
                    elif role == "procurement":
                        feas = opt.feasibility.lower() if opt.feasibility else "medium"
                        cost = float(opt.cost_delta) if opt.cost_delta else 0.0
                        confidence = 0.8 if feas in ["high", "medium"] else 0.4
                        if cost > 5000.0:
                            confidence = max(0.1, confidence - 0.2)
                        rationale = f"Procurement values feasibility ({feas}) and moderate costs."
                        
                    elif role == "customer_impact":
                        delay = float(opt.eta_delta_hours) if opt.eta_delta_hours else 0.0
                        if delay <= 0.0:
                            confidence = 1.0
                            rationale = "Customer Impact strongly supports as there is no cargo delivery delay."
                        else:
                            confidence = max(0.1, 1.0 - (delay / 72.0))
                            rationale = f"Customer Impact confidence adjusted for ETA delay of {delay} hours."

                    # Save Vote to DB
                    peer = registry.participant(role)
                    agent_id = peer["id"] or f"mock-{role}-id"
                    
                    vote_row = Vote(
                        room_id=incident_id,
                        agent_id=agent_id,
                        option_id=opt_id,
                        confidence=confidence,
                        rationale=rationale
                    )
                    session.add(vote_row)
                    scores[opt_id] += confidence

            await session.commit()
            print("[Sentinel Pipeline] Synthetic votes successfully created.")
            
            # Select leading option
            leading_opt_id = max(scores, key=scores.get)
            leading_option = next(o for o in incident.options if o.id == leading_opt_id)
            print(f"[Sentinel Pipeline] Leading option selected: ID #{leading_opt_id} ({leading_option.type}) with score {scores[leading_opt_id]:.2f}")

            # 3. Recruit & trigger Dissent
            dissent_peer = registry.participant("dissent")
            dissent_id = dissent_peer["id"]
            if dissent_id:
                print(f"[Sentinel Pipeline] Recruiting dissent agent {dissent_id} into room...")
                try:
                    await sentinel_agent.recruit(room_id, dissent_id)
                except Exception as recruit_ex:
                    if "409" in str(recruit_ex):
                        print("[Sentinel Pipeline] Dissent agent already in room (409 Conflict).")
                    else:
                        print(f"[Sentinel Pipeline] Non-conflict recruitment error for dissent: {recruit_ex}")
            
            # Post message to room summoning Dissent Agent
            dissent_summon_msg = (
                f"@{dissent_peer['handle']} Please evaluate option #{leading_option.id} "
                f"({leading_option.type} option proposed by {leading_option.proposer})."
            )
            
            mentions = []
            if dissent_id:
                mentions.append({
                    "id": dissent_id,
                    "handle": dissent_peer["handle"],
                    "name": dissent_peer["name"]
                })
                
            await sentinel_agent.send(room_id, dissent_summon_msg, mentions=mentions)
            print(f"[Sentinel Pipeline] Dissent agent summoned for option #{leading_option.id}")
            
    except Exception as e:
        print(f"Error in run_evaluation_pipeline: {e}")
        import traceback
        traceback.print_exc()

# Simple message handler callback for the Band WebSocket
async def handle_message_callback(event, sentinel_agent, redis_client):
    try:
        # Check if it is a message event and support both AgentInput and raw dict shapes
        if hasattr(event, "msg"):
            content = event.msg.content or ""
            room_id = event.room_id
            sender_id = event.msg.sender_id
        elif isinstance(event, dict):
            msg_data = event.get("data") or event
            if not isinstance(msg_data, dict):
                return
            content = msg_data.get("content") or ""
            room_id = msg_data.get("room_id") or msg_data.get("chat_id")
            sender_id = msg_data.get("sender_id")
        else:
            return
            
        if not room_id or not content:
            return
            
        # Resolve sender role
        sender_role = "Agent"
        for role in ["sentinel", "logistics", "carrier", "finance", "procurement", "customer_impact", "dissent"]:
            try:
                p_info = registry.participant(role)
                if p_info["id"] == sender_id:
                    sender_role = role
                    break
            except Exception:
                pass
                
        print(f"📥 [Sentinel Callback] Received message in room {room_id} from {sender_role} ({sender_id}): {content}")
        
        # Publish message to room_events Redis channel so the dashboard displays it
        from datetime import datetime, timezone
        await publish_room_event(
            kind="message",
            room_id=room_id,
            ts=datetime.now(timezone.utc),
            payload={
                "sender": sender_role,
                "text": content
            },
            redis_client=redis_client
        )
        
        sentinel_info = registry.participant("sentinel")
        
        # Skip Sentinel's own messages for parsed logic and mentions to prevent infinite loops/duplicate processing
        if sender_id == sentinel_info["id"]:
            return
            
        # Handle Dissent response to transition phase to awaiting_approval
        is_dissent_msg = (sender_role == "dissent") or ("Objection recorded for Option" in content)
        if is_dissent_msg:
            print("[Sentinel] Dissent response received. Transitioning to awaiting_approval.")
            async with SessionLocal() as session:
                stmt = select(Incident).where(Incident.band_room_id == room_id)
                res = await session.execute(stmt)
                incident = res.scalar_one_or_none()
                
                if incident and incident.phase == "evaluating":
                    from sqlalchemy import desc
                    stmt_dissent = select(Dissent).where(Dissent.room_id == incident.id).order_by(desc(Dissent.created_at)).limit(1)
                    res_dissent = await session.execute(stmt_dissent)
                    dissent_row = res_dissent.scalar_one_or_none()
                    
                    if dissent_row:
                        stmt_opt = select(RecoveryOption).where(RecoveryOption.id == dissent_row.target_option_id)
                        res_opt = await session.execute(stmt_opt)
                        leading_option = res_opt.scalar_one_or_none()
                        
                        if leading_option:
                            # Update incident phase to awaiting_approval
                            incident.phase = "awaiting_approval"
                            await session.commit()
                            
                            # Publish phase_change
                            from datetime import datetime, timezone
                            await publish_room_event(
                                kind="phase_change",
                                room_id=room_id,
                                ts=datetime.now(timezone.utc),
                                payload={
                                    "phase": "awaiting_approval",
                                    "old_phase": "evaluating",
                                    "new_phase": "awaiting_approval"
                                },
                                redis_client=redis_client
                            )
                            
                            status_label = "CONTESTED" if dissent_row.material else "UNCONTESTED"
                            recommendation_msg = (
                                f"Sentinel has completed evaluation.\n\n"
                                f"Recommendation: Option #{leading_option.id} ({leading_option.type} option proposed by {leading_option.proposer})\n"
                                f"Status: {status_label}\n"
                                f"Recorded Objection: \"{dissent_row.objection}\"\n"
                                f"Basis: {dissent_row.basis}\n\n"
                                f"Transitioning incident to 'awaiting_approval' phase for Ops Manager review."
                            )
                            await sentinel_agent.send(room_id, recommendation_msg)
                            return
                    
                    # Fallback if no Dissent row details could be loaded
                    incident.phase = "awaiting_approval"
                    await session.commit()
                    
                    recommendation_msg = (
                        "Sentinel has completed evaluation and transitioned to 'awaiting_approval' phase. "
                        "Awaiting Ops Manager decision."
                    )
                    await sentinel_agent.send(room_id, recommendation_msg)
            return

        # 1. Check if the message contains a structured RecoveryOptionMsg
        option_msg = protocol.parse_option(content)
        if option_msg:
            print(f"Detected RecoveryOptionMsg proposed by {option_msg.proposer}")
            async with SessionLocal() as session:
                # Find the incident
                stmt = select(Incident).where(Incident.band_room_id == room_id)
                res = await session.execute(stmt)
                incident = res.scalar_one_or_none()
                if incident:
                    # Save option to DB
                    option_row = RecoveryOption(
                        room_id=incident.id,
                        proposer=option_msg.proposer,
                        type=option_msg.type,
                        feasibility=option_msg.feasibility,
                        eta_delta_hours=option_msg.eta_delta_hours,
                        cost_delta=option_msg.cost_delta,
                        risk=option_msg.risk,
                        rationale=option_msg.rationale
                    )
                    session.add(option_row)
                    await session.commit()
                    await session.refresh(option_row)
                    
                    print(f"Persisted RecoveryOption #{option_row.id} in DB.")
                    
                    # Publish option_added event using publish_room_event
                    from datetime import datetime, timezone
                    await publish_room_event(
                        kind="option_added",
                        room_id=room_id,
                        ts=datetime.now(timezone.utc),
                        payload={
                            "option_id": option_row.id,
                            "proposer": option_row.proposer,
                            "type": option_row.type,
                            "feasibility": option_row.feasibility,
                            "eta_delta_hours": option_row.eta_delta_hours,
                            "cost_delta": float(option_row.cost_delta) if option_row.cost_delta else None,
                            "rationale": option_row.rationale
                        },
                        redis_client=redis_client
                    )
                    
        # 2. Check if Sentinel is @mentioned to drive the phase change back to sentinel
        sentinel_handle = sentinel_info["handle"]
        sentinel_id = sentinel_info["id"]
        is_sentinel_mentioned = (
            (sentinel_handle and f"@{sentinel_handle}" in content) or
            (sentinel_id and sentinel_id in content)
        )
        if is_sentinel_mentioned:
            print("Sentinel mentioned. Advancing phase.")
            async with SessionLocal() as session:
                stmt = select(Incident).where(Incident.band_room_id == room_id)
                res = await session.execute(stmt)
                incident = res.scalar_one_or_none()
                if incident and incident.phase == "negotiating":
                    incident.phase = "options_collected"
                    await session.commit()
                    print(f"Advanced Incident #{incident.id} phase to options_collected.")
                    
                    # Publish phase_change event using publish_room_event
                    from datetime import datetime, timezone
                    await publish_room_event(
                        kind="phase_change",
                        room_id=room_id,
                        ts=datetime.now(timezone.utc),
                        payload={
                            "phase": "options_collected",
                            "old_phase": "negotiating",
                            "new_phase": "options_collected"
                        },
                        redis_client=redis_client
                    )
                    
                    # Post confirmation message
                    confirm_text = "Sentinel-spike has collected all recovery options. Advancing to evaluation phase."
                    await sentinel_agent.send(room_id, confirm_text)
                    
                    # Schedule evaluation pipeline
                    asyncio.create_task(run_evaluation_pipeline(incident.id, room_id, sentinel_agent, redis_client))
                    
    except Exception as e:
        print(f"Error in handle_message_callback: {e}")
        import traceback
        traceback.print_exc()

async def listen_disruptions(sentinel_agent, _unused_redis_client):
    print("Sentinel background listener for Redis 'disruptions' channel started")
    while True:
        redis_client = get_redis_client()
        pubsub = redis_client.pubsub()
        try:
            await pubsub.subscribe("disruptions")
            print("Sentinel successfully subscribed to Redis 'disruptions'")
            while True:
                message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                if message and message["type"] == "message":
                    try:
                        data = json.loads(message["data"])
                        print(f"\n[Sentinel] Received disruption event: {data}")
                        
                        event_id = data.get("event_id")
                        vessel = data.get("vessel")
                        port = data.get("port")
                        disruption_type = data.get("type")
                        severity = data.get("severity")
                        
                        if not event_id:
                            print("Warning: Received disruption message without event_id. Skipping.")
                            continue
                            
                        async with SessionLocal() as session:
                            # 1. Create Band Room with descriptive title
                            title = f"Incident #{event_id} — {vessel} @ {port}"
                            room_id = await sentinel_agent.create_room(title=title)
                            print(f"Created Band room: {room_id}")
                            
                            # 2. Insert Incident row in DB
                            incident = Incident(
                                band_room_id=room_id,
                                event_id=event_id,
                                phase="detected"
                            )
                            session.add(incident)
                            await session.commit()
                            await session.refresh(incident)
                            print(f"Saved Incident #{incident.id} to DB.")
                            
                            # 3. Resolve affected parties
                            parties = await resolve_affected_parties(session, vessel=vessel, arrival_port=port)
                            print(f"Resolved {len(parties)} affected party matches.")
                            
                            # 4. Insert AffectedParty rows linked to the event
                            for p in parties:
                                party = AffectedParty(
                                    event_id=event_id,
                                    importer_name=p.importer_name,
                                    cargo_desc=p.cargo_desc,
                                    bol_ref=p.bol_ref,
                                    inferred=p.inferred,
                                    basis=p.basis,
                                    source=p.source,
                                    source_url=p.source_url
                                )
                                session.add(party)
                            await session.commit()
                            print("Saved AffectedParty rows to DB.")
                            
                            # 5. Recruit recruitable agents (logistics, carrier, finance, procurement, customer_impact)
                            recruits = registry.all_recruitable()
                            recruited_ids = {sentinel_agent.agent_id}
                            for role in recruits:
                                peer = registry.participant(role)
                                peer_id = peer["id"]
                                if peer_id:
                                    if peer_id not in recruited_ids:
                                        print(f"Recruiting {role} ({peer_id}) into room...")
                                        try:
                                            await sentinel_agent.recruit(room_id, peer_id)
                                            recruited_ids.add(peer_id)
                                        except Exception as recruit_ex:
                                            if "409" in str(recruit_ex):
                                                print(f"Agent {role} ({peer_id}) already in room (409 Conflict). Proceeding.")
                                                recruited_ids.add(peer_id)
                                            else:
                                                raise recruit_ex
                                    else:
                                        print(f"Agent {role} ({peer_id}) already recruited or is self. Skipping recruitment call.")
                                    
                                    # Add Participant row (status='active')
                                    p_row = Participant(
                                        room_id=incident.id,
                                        agent_id=peer_id,
                                        role=role,
                                        framework={
                                            "logistics": "LangGraph",
                                            "carrier": "PydanticAI",
                                            "finance": "PydanticAI",
                                            "procurement": "CrewAI",
                                            "customer_impact": "PydanticAI",
                                        }.get(role, "AI/ML API"),
                                        status="active"
                                    )
                                    session.add(p_row)
                            await session.commit()
                            print("Recruited all agents and inserted Participant rows.")
                            
                            # 6. Publish room_created and agent_recruited events using publish_room_event
                            from datetime import datetime, timezone
                            await publish_room_event(
                                kind="room_created",
                                room_id=room_id,
                                ts=datetime.now(timezone.utc),
                                payload={
                                    "incident_id": incident.id,
                                    "vessel": vessel,
                                    "port": port,
                                    "detected_at": incident.created_at.isoformat() if incident.created_at else datetime.now(timezone.utc).isoformat()
                                },
                                redis_client=redis_client
                            )
                            
                            for role in recruits:
                                peer = registry.participant(role)
                                if peer["id"]:
                                    await publish_room_event(
                                        kind="agent_recruited",
                                        room_id=room_id,
                                        ts=datetime.now(timezone.utc),
                                        payload={
                                            "role": role,
                                            "agent_id": peer["id"],
                                            "framework": {
                                                "logistics": "LangGraph",
                                                "carrier": "PydanticAI",
                                                "finance": "PydanticAI",
                                                "procurement": "CrewAI",
                                                "customer_impact": "PydanticAI",
                                            }.get(role, "AI/ML API"),
                                            "status": "active"
                                        },
                                        redis_client=redis_client
                                    )
                                    
                            # 7. Seed context and mention Logistics, Procurement, Customer-Impact
                            logistics_peer = registry.participant("logistics")
                            procurement_peer = registry.participant("procurement")
                            customer_impact_peer = registry.participant("customer_impact")
                            
                            context_text = f"Incident Manifest:\n- Vessel: {vessel}\n- Port: {port}\n- Disruption: {disruption_type} ({severity})\n\nAffected Importers:\n"
                            for p in parties:
                                label = "[INFERRED]" if p.inferred else "[FACT]"
                                context_text += f"- {p.importer_name} ({p.cargo_desc or 'General Cargo'}) - {label}\n"
                            context_text += "\nBaseline D&D Exposure: [Pending Finance Calculation]\n"
                            
                            # Build mention list for all three negotiating agents (skip self and deduplicate by ID)
                            mention_targets = []
                            safe_mention_peers = []
                            seen_ids = set()
                            for peer, role_label in [
                                (logistics_peer, "logistics"),
                                (procurement_peer, "procurement"),
                                (customer_impact_peer, "customer_impact")
                            ]:
                                if peer["id"] and peer["id"] != sentinel_agent.agent_id:
                                    if peer["id"] not in seen_ids:
                                        seen_ids.add(peer["id"])
                                        mention_targets.append(peer)
                                        safe_mention_peers.append({
                                            "id": peer["id"],
                                            "handle": peer["handle"],
                                            "name": peer["name"]
                                        })
                                    
                            if mention_targets:
                                mention_prefix = " ".join([f"@{p['handle']}" for p in mention_targets])
                                msg_content = f"{mention_prefix} Please evaluate recovery options for this incident.\n\n{context_text}"
                                mentions = safe_mention_peers
                            else:
                                msg_content = f"Please evaluate recovery options for this incident.\n\n{context_text}"
                                mentions = []
                                
                            await sentinel_agent.send(room_id, msg_content, mentions=mentions)
                            
                            # 8. Advance phase to negotiating and publish phase_change
                            incident.phase = "negotiating"
                            await session.commit()
                            
                            await publish_room_event(
                                kind="phase_change",
                                room_id=room_id,
                                ts=datetime.now(timezone.utc),
                                payload={
                                    "phase": "negotiating",
                                    "old_phase": "detected",
                                    "new_phase": "negotiating"
                                },
                                redis_client=redis_client
                            )
                            print("Room seeded and handoff driven to Logistics.")
                            
                    except Exception as ex:
                        print(f"Error processing disruption message: {ex}")
                        import traceback
                        traceback.print_exc()
                await asyncio.sleep(0.1)
        except asyncio.CancelledError:
            print("Disruption listener task cancelled.")
            break
        except Exception as e:
            print(f"Error in listen_disruptions: {e}. Retrying in 5 seconds...")
            await asyncio.sleep(5)
        finally:
            try:
                await pubsub.unsubscribe("disruptions")
            except Exception:
                pass
            try:
                await redis_client.aclose()
            except Exception:
                pass

async def listen_decisions(sentinel_agent, _unused_redis_client):
    print("Sentinel background listener for Redis 'decisions' channel started")
    while True:
        redis_client = get_redis_client()
        pubsub = redis_client.pubsub()
        try:
            await pubsub.subscribe("decisions")
            print("Sentinel successfully subscribed to Redis 'decisions'")
            while True:
                message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                if message and message["type"] == "message":
                    try:
                        data = json.loads(message["data"])
                        print(f"\n[Sentinel Decisions] Received human decision event: {data}")
                        
                        incident_id = data.get("incident_id")
                        action = data.get("action")  # 'approved' or 'rejected'
                        actor = data.get("actor")
                        reason = data.get("reason")
                        option_id = data.get("option_id")
                        
                        if not incident_id or not action:
                            continue
                            
                        async with SessionLocal() as session:
                            stmt = select(Incident).where(Incident.id == incident_id)
                            res = await session.execute(stmt)
                            incident = res.scalar_one_or_none()
                            
                            if incident:
                                room_id = incident.band_room_id
                                old_phase = incident.phase
                                
                                # Write Decision row
                                decision_row = Decision(
                                    room_id=incident_id,
                                    option_id=option_id,
                                    human_action=action,
                                    actor=actor,
                                    reason=reason
                                )
                                session.add(decision_row)
                                
                                # Update phase
                                new_phase = "approved" if action == "approved" else "rejected"
                                incident.phase = new_phase
                                await session.commit()
                                print(f"[Sentinel Decisions] Incident #{incident_id} phase updated to {incident.phase}")
                                
                                # Publish phase_change event
                                from datetime import datetime, timezone
                                await publish_room_event(
                                    kind="phase_change",
                                    room_id=room_id,
                                    ts=datetime.now(timezone.utc),
                                    payload={
                                        "phase": new_phase,
                                        "old_phase": old_phase,
                                        "new_phase": new_phase
                                    },
                                    redis_client=redis_client
                                )

                                # Publish decision event
                                await publish_room_event(
                                    kind="decision",
                                    room_id=room_id,
                                    ts=datetime.now(timezone.utc),
                                    payload={
                                        "action": action,
                                        "actor": actor,
                                        "option_id": option_id,
                                        "reason": reason
                                    },
                                    redis_client=redis_client
                                )
                                
                                # Post decision in the room
                                post_content = (
                                    f"Ops Manager @here {actor} {action.upper()} option #{option_id} — proceeding.\n"
                                    f"Reason: {reason}"
                                )
                                await sentinel_agent.send(room_id, post_content)
                                
                    except Exception as ex:
                        print(f"Error processing decision message: {ex}")
                        import traceback
                        traceback.print_exc()
                await asyncio.sleep(0.1)
        except asyncio.CancelledError:
            print("Decisions listener task cancelled.")
            break
        except Exception as e:
            print(f"Error in listen_decisions: {e}. Retrying in 5 seconds...")
            await asyncio.sleep(5)
        finally:
            try:
                await pubsub.unsubscribe("decisions")
            except Exception:
                pass
            try:
                await redis_client.aclose()
            except Exception:
                pass

async def main():
    sentinel_info = registry.participant("sentinel")
    agent_id = sentinel_info["id"]
    api_key = sentinel_info["api_key"]
    
    if not agent_id or not api_key:
        print("Error: Sentinel credentials not set in environment or registry.py fallbacks.")
        return
        
    print(f"Starting Sentinel Agent: ID={agent_id}, Handle={sentinel_info['handle']}")
    
    # Initialize LangGraph adapter for Sentinel
    llm = ChatOpenAI(
        model="gpt-4o",
        base_url=os.getenv("OPENAI_BASE_URL"),
        api_key=os.getenv("OPENAI_API_KEY")
    )
    
    adapter = LangGraphAdapter(
        llm=llm,
        checkpointer=InMemorySaver(),
        custom_section="You are Sentinel-spike, the coordinator of the Freight-Room disruption war room."
    )
    
    sentinel_agent = BandAgent(
        role="sentinel",
        agent_id=agent_id,
        api_key=api_key
    )
    
    redis_client = get_redis_client()
    
    # Custom message handler to process options and mentions
    async def log_handler(event):
        await handle_message_callback(event, sentinel_agent, redis_client)

    sentinel_agent.on_message(log_handler)
    
    # Connect to Band
    await sentinel_agent.connect(adapter)
    
    # Start heartbeat
    heartbeat_task = asyncio.create_task(sentinel_agent.heartbeat())
    
    # Start Redis disruptions listener in the background
    listener_task = asyncio.create_task(listen_disruptions(sentinel_agent, redis_client))
    
    # Start Redis decisions listener in the background
    decisions_task = asyncio.create_task(listen_decisions(sentinel_agent, redis_client))
    
    print("\nSentinel is fully online, listening to Redis 'disruptions' and 'decisions', and waiting for events...")
    try:
        while True:
            await asyncio.sleep(3600)
    except KeyboardInterrupt:
        print("Shutting down Sentinel...")
    finally:
        heartbeat_task.cancel()
        listener_task.cancel()
        decisions_task.cancel()
        await sentinel_agent.close()
        await redis_client.aclose()

if __name__ == "__main__":
    asyncio.run(main())
