from pathlib import Path

from beatbuddy.models import SongJob
from beatbuddy.orchestrator import Orchestrator
from beatbuddy.store import write_model


def test_load_job_manifest_normalizes_output_dir(tmp_path: Path) -> None:
    project_root = tmp_path
    manifest = project_root / "song_job.json"
    source = project_root / "song.wav"
    source.write_bytes(b"fake")

    write_model(
        manifest,
        SongJob(
            id="manifest-job",
            input_path=str(source),
            output_dir="relative\\ignored",
            target_bpm=98.0,
            drumset_preset="Rock 1",
            preferred_song_category="english",
            song_category_locked=True,
        ),
    )

    orchestrator = Orchestrator(project_root=project_root)
    job = orchestrator.load_job_manifest(manifest)

    assert job.id == "manifest-job"
    assert Path(job.output_dir) == project_root / "work" / "jobs" / "manifest-job"
    assert job.preferred_song_category == "English"
    assert job.song_category_locked is True
    assert (project_root / "work" / "jobs" / "manifest-job" / "song_job.json").exists()
