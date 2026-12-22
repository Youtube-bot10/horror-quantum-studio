import json
import shutil
import sys
from datetime import datetime, timezone

from agents.config import (
    WORK_DIR,
    ASSETS_DIR,
    AUDIO_DIR,
    FRAMES_DIR,
    SCENES_DIR,
    OUTPUT_DIR,
    load_project_state,
    save_project_state,
    load_story_memory,
    save_story_memory,
    should_checkpoint_exit,
)

# Import each specialized Quantum Master Agent via importlib (filenames start with digits)
import importlib

agent_00 = importlib.import_module("agents.00_true_story_researcher")
agent_01a = importlib.import_module("agents.01a_story_writer")
agent_01b = importlib.import_module("agents.01b_script_doctor")
agent_02 = importlib.import_module("agents.02_quantum_director")
agent_03 = importlib.import_module("agents.03_voice_actor_master")
agent_04 = importlib.import_module("agents.04_frame_animator_master")
agent_05 = importlib.import_module("agents.05_cinema_mixer_master")
agent_06 = importlib.import_module("agents.06_monetization_auditor")
agent_07 = importlib.import_module("agents.07_youtube_uploader")


def _clean_workspace_for_new_episode() -> None:
    """Clears previous episode's temporary files cleanly before starting a brand new episode."""
    if WORK_DIR.exists():
        shutil.rmtree(WORK_DIR, ignore_errors=True)
    for d in [WORK_DIR, ASSETS_DIR, AUDIO_DIR, FRAMES_DIR, SCENES_DIR, OUTPUT_DIR]:
        d.mkdir(parents=True, exist_ok=True)


def _record_episode_in_permanent_memory(script: dict) -> None:
    """Locks title, location, ghost concept & twists in story_memory.json so nothing EVER repeats."""
    memory = load_story_memory()

    title = script.get("title_hindi", "").strip()
    if title and title not in memory["used_titles"]:
        memory["used_titles"].append(title)

    loc = script.get("setting_location", "").strip()
    if loc and loc not in memory["used_locations"]:
        memory["used_locations"].append(loc)

    ghost_name = script.get("ghost_dna", {}).get("entity_name", "").strip()
    if ghost_name and ghost_name not in memory["used_ghost_concepts"]:
        memory["used_ghost_concepts"].append(ghost_name)

    climax = script.get("plot_twists", {}).get("climax_twist", "").strip()
    if climax and climax not in memory["used_twists"]:
        memory["used_twists"].append(climax)

    if script.get("is_true_story"):
        memory["last_true_story_date"] = datetime.now(timezone.utc).isoformat()
        tk = script.get("true_story_key")
        if tk and tk not in memory["used_true_story_keys"]:
            memory["used_true_story_keys"].append(tk)

    memory["episodes_completed"] = int(memory.get("episodes_completed", 0)) + 1
    save_story_memory(memory)
    print(f"[Orchestrator] Permanent Story Memory Updated! Total Episodes Completed: {memory['episodes_completed']}")


def run_quantum_pipeline() -> None:
    state = load_project_state()
    stage = state.get("stage", "NEW")

    # If cache expired mid-project and workspace files vanished, safely restart current episode from NEW
    if stage not in ("NEW", "UPLOADED") and not (WORK_DIR / "00_episode_brief.json").exists():
        print(f"[Orchestrator] Workspace files missing for stage '{stage}'. Resetting cleanly to NEW...")
        stage = "NEW"

    if stage in ("NEW", "UPLOADED"):
        print("\n============================================================")
        print("  QUANTUM HORROR STUDIO — STARTING BRAND NEW EPISODE")
        print("============================================================\n")
        _clean_workspace_for_new_episode()
        ep_id = datetime.now(timezone.utc).strftime("ep_%Y%m%d_%H%M%S")
        state = {
            "episode_id": ep_id,
            "stage": "NEW",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "completed_scenes": [],
            "audit_attempts": 0,
        }
        save_project_state(state)
        stage = "NEW"
    else:
        print(f"\n[Orchestrator] RESUMING EPISODE {state.get('episode_id')} FROM CHECKPOINT STAGE: {stage}\n")

    # ---------------- STAGE 1: RESEARCH & CONCEPT ----------------
    if stage == "NEW":
        agent_00.generate_episode_brief()
        state["stage"] = "BRIEF_DONE"
        save_project_state(state)
        stage = "BRIEF_DONE"

    # ---------------- STAGE 2: WRITER #1 (LONG-FORM DRAFT) ----------------
    if stage == "BRIEF_DONE":
        agent_01a.write_master_script()
        state["stage"] = "DRAFT_DONE"
        save_project_state(state)
        stage = "DRAFT_DONE"

    # ---------------- STAGE 3: WRITER #2 (DOUBLE-CHECK SCRIPT DOCTOR) ----------------
    if stage == "DRAFT_DONE":
        agent_01b.polish_and_double_check_script()
        state["stage"] = "SCRIPT_DONE"
        save_project_state(state)
        stage = "SCRIPT_DONE"

    # ---------------- STAGE 4: QUANTUM DIRECTOR (CAM, LIGHT, SFX, GHOST LOCK) ----------------
    if stage == "SCRIPT_DONE":
        agent_02.create_quantum_direction_plan()
        state["stage"] = "DIRECTION_DONE"
        save_project_state(state)
        stage = "DIRECTION_DONE"

    # ---------------- STAGE 5: MULTI-CHARACTER VOICE STUDIO ----------------
    if stage == "DIRECTION_DONE":
        agent_03.build_voice_tracks()
        state["stage"] = "VOICES_DONE"
        save_project_state(state)
        stage = "VOICES_DONE"

        if should_checkpoint_exit(buffer_seconds=600):
            print("[Orchestrator] Checkpoint pause after VOICES_DONE. Resuming animation on next cloud run!")
            return

    # ---------------- STAGE 6: TRUE 24-FPS CODE-RENDERED ANIMATION ----------------
    if stage == "VOICES_DONE":
        all_done = agent_04.render_all_animated_scenes()
        if not all_done:
            print("[Orchestrator] Multi-day checkpoint saved mid-animation. Exiting cleanly for next run!")
            return
        state = load_project_state()
        state["stage"] = "ANIMATION_DONE"
        save_project_state(state)
        stage = "ANIMATION_DONE"

        if should_checkpoint_exit(buffer_seconds=480):
            print("[Orchestrator] Checkpoint pause after ANIMATION_DONE. Mixing & uploading on next run!")
            return

    # ---------------- STAGE 7: CINEMA BGM/SFX MIXER (ZERO CAPTIONS) ----------------
    if stage == "ANIMATION_DONE":
        agent_05.assemble_master_video()
        state["stage"] = "MIXED_DONE"
        save_project_state(state)
        stage = "MIXED_DONE"

    # ---------------- STAGE 8: MONETIZATION & SAFE-ON AUDITOR ----------------
    if stage == "MIXED_DONE":
        report = agent_06.run_monetization_and_quality_audit()
        if not report.get("approved_for_upload"):
            attempts = int(state.get("audit_attempts", 0)) + 1
            state["audit_attempts"] = attempts
            if attempts < 2:
                print(
                    f"[Orchestrator] Auditor rejected episode (Attempt {attempts}). "
                    "Sending back to Writer #2 (Script Doctor) for automatic upgrade on next run!"
                )
                state["stage"] = "DRAFT_DONE"
                state["completed_scenes"] = []
                save_project_state(state)
                return
            else:
                print("[Orchestrator] Episode failed audit twice. Stopping safely to protect channel monetization!")
                save_project_state(state)
                sys.exit(1)

        state["stage"] = "AUDITED_DONE"
        save_project_state(state)
        stage = "AUDITED_DONE"

    # ---------------- STAGE 9: THUMBNAIL + SEO + YOUTUBE AUTO-UPLOAD ----------------
    if stage == "AUDITED_DONE":
        result = agent_07.publish_to_youtube()
        script = json.loads((WORK_DIR / "01b_final_script.json").read_text(encoding="utf-8"))
        _record_episode_in_permanent_memory(script)

        state["stage"] = "UPLOADED"
        state["last_upload_result"] = result
        save_project_state(state)

        print("\n============================================================")
        print(f"  EPISODE COMPLETE! -> {result.get('title')}")
        if result.get("url"):
            print(f"  LIVE ON YOUTUBE: {result['url']}")
        print("============================================================\n")


if __name__ == "__main__":
    run_quantum_pipeline()
