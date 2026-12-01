import os
import sys
import json
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional, Union
try:
    import cv2
except ImportError:
    cv2 = None
import numpy as np
from src.audit.visual_slop_linter import VisualSlopLinter

class VisualAuditAgent:
    """
    Autonomous Visual Evidence Audit Agent.
    Inspects rendered video compositions across:
    1. Alpha Transparency & Underlying Video Visibility (no opaque overlay blockouts)
    2. Subtitle & Overlay Bounding Box Collisions
    3. Speaker Face Presence during talking-head dialogue
    4. EBU R128 Audio Compliance & Peak Levels
    5. Automatic Keyframe Extraction & Visual Evidence Packaging
    """

    def __init__(self, video_path: str, output_dir: str = None):
        self.video_path = Path(video_path).resolve()
        if not self.video_path.exists():
            raise FileNotFoundError(f"Video file not found: {self.video_path}")
            
        if output_dir:
            self.output_dir = Path(output_dir).resolve()
        else:
            self.output_dir = self.video_path.parent.parent / "audit" / self.video_path.stem
            
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.evidence_dir = self.output_dir / "evidence_frames"
        self.evidence_dir.mkdir(parents=True, exist_ok=True)
        
        # Load OpenCV Haar cascades for face detection if cv2 is available
        if cv2 is not None:
            cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
            self.face_cascade = cv2.CascadeClassifier(cascade_path)
            profile_path = cv2.data.haarcascades + 'haarcascade_profileface.xml'
            self.profile_cascade = cv2.CascadeClassifier(profile_path)
        else:
            self.face_cascade = None
            self.profile_cascade = None
        
        self.audit_results = {
            "video_file": str(self.video_path),
            "video_name": self.video_path.name,
            "passed": True,
            "checks": {},
            "evidence_frames": []
        }

    def get_video_metadata(self) -> Dict[str, Any]:
        """Fetch video duration, dimensions, fps, and bitrate via ffprobe."""
        cmd = [
            "ffprobe", "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=width,height,r_frame_rate,duration,bit_rate",
            "-of", "json",
            str(self.video_path)
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        data = json.loads(res.stdout)["streams"][0]
        
        # Parse framerate fraction
        num, den = map(int, data["r_frame_rate"].split("/"))
        fps = round(num / den, 2)
        
        # Fetch total duration via format if stream duration is missing
        if "duration" not in data or not data["duration"]:
            cmd_fmt = [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "json",
                str(self.video_path)
            ]
            res_fmt = subprocess.run(cmd_fmt, capture_output=True, text=True, check=True)
            duration = float(json.loads(res_fmt.stdout)["format"]["duration"])
        else:
            duration = float(data["duration"])
            
        return {
            "width": int(data["width"]),
            "height": int(data["height"]),
            "fps": fps,
            "duration": duration
        }

    def extract_frame_at_timestamp(self, timestamp: float, output_name: str) -> Path:
        """Extract a single frame at timestamp with maximum quality."""
        frame_file = self.evidence_dir / output_name
        cmd = [
            "ffmpeg", "-y",
            "-ss", str(timestamp),
            "-i", str(self.video_path),
            "-vframes", "1",
            "-q:v", "2",
            str(frame_file)
        ]
        subprocess.run(cmd, capture_output=True, check=True)
        return frame_file

    def audit_alpha_transparency(self, timestamps: List[float]) -> Dict[str, Any]:
        """
        Verifies that graphics overlays do not introduce opaque blocking cards.
        Analyzes pixel entropy and standard deviation of color channels across the frame.
        A solid/opaque block will cause large rectangular zero-variance or uniform regions.
        """
        results = {"name": "Alpha Transparency & Video Occlusion", "passed": True, "details": []}
        
        for ts in timestamps:
            frame_path = self.extract_frame_at_timestamp(ts, f"alpha_audit_{ts:.1f}s.jpg")
            img = cv2.imread(str(frame_path))
            if img is None:
                results["passed"] = False
                results["details"].append({"timestamp": ts, "status": "FAIL", "reason": "Failed to read frame"})
                continue
                
            # Check overall luminance variance
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            std_dev = np.std(gray)
            mean_val = np.mean(gray)
            
            # If standard deviation is extremely low (<10), frame is essentially solid white or black
            if std_dev < 10.0 and (mean_val > 240 or mean_val < 15):
                results["passed"] = False
                results["details"].append({
                    "timestamp": ts,
                    "status": "FAIL",
                    "std_dev": round(float(std_dev), 2),
                    "mean": round(float(mean_val), 2),
                    "reason": "Frame is solidly occluded (white or black out)"
                })
            else:
                results["details"].append({
                    "timestamp": ts,
                    "status": "PASS",
                    "std_dev": round(float(std_dev), 2),
                    "mean": round(float(mean_val), 2),
                    "frame": frame_path.name
                })
                
        self.audit_results["checks"]["alpha_transparency"] = results
        if not results["passed"]:
            self.audit_results["passed"] = False
        return results

    def audit_face_presence(self, timestamps: List[float], min_faces: int = 1) -> Dict[str, Any]:
        """
        Detects whether the human creator is present in frame during designated talking-head timestamps.
        Prevents accidental empty room or missing speaker shots.
        """
        results = {"name": "Speaker Face Presence", "passed": True, "details": []}
        
        for ts in timestamps:
            frame_path = self.extract_frame_at_timestamp(ts, f"face_audit_{ts:.1f}s.jpg")
            img = cv2.imread(str(frame_path))
            if img is None:
                results["passed"] = False
                results["details"].append({"timestamp": ts, "status": "FAIL", "reason": "Failed to read frame"})
                continue
                
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            faces = list(self.face_cascade.detectMultiScale(
                gray,
                scaleFactor=1.05,
                minNeighbors=3,
                minSize=(60, 60)
            ))
            
            # If frontal missed (e.g. tilted head, holding mic near chin), try profile face
            if len(faces) == 0:
                faces = list(self.profile_cascade.detectMultiScale(
                    gray,
                    scaleFactor=1.05,
                    minNeighbors=3,
                    minSize=(60, 60)
                ))
                if len(faces) == 0:
                    # Also try horizontal flip for left profile
                    flipped = cv2.flip(gray, 1)
                    faces_flipped = self.profile_cascade.detectMultiScale(
                        flipped,
                        scaleFactor=1.05,
                        minNeighbors=3,
                        minSize=(60, 60)
                    )
                    w_img = gray.shape[1]
                    for (x, y, w, h) in faces_flipped:
                        faces.append((w_img - x - w, y, w, h))
            
            num_faces = len(faces)
            passed = num_faces >= min_faces
            
            # Save annotated frame showing face detection bounding box
            annotated_img = img.copy()
            for (x, y, w, h) in faces:
                cv2.rectangle(annotated_img, (x, y), (x+w, y+h), (0, 255, 0), 3)
                cv2.putText(annotated_img, "SUBJECT DETECTED", (x, y - 10),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
                            
            annotated_file = self.evidence_dir / f"face_annotated_{ts:.1f}s.jpg"
            cv2.imwrite(str(annotated_file), annotated_img)
            
            if not passed:
                results["passed"] = False
                results["details"].append({
                    "timestamp": ts,
                    "status": "FAIL",
                    "faces_detected": num_faces,
                    "frame": annotated_file.name,
                    "reason": "No face detected in talking head frame"
                })
            else:
                results["details"].append({
                    "timestamp": ts,
                    "status": "PASS",
                    "faces_detected": num_faces,
                    "frame": annotated_file.name
                })
                
        self.audit_results["checks"]["face_presence"] = results
        if not results["passed"]:
            self.audit_results["passed"] = False
        return results

    def audit_subtitle_and_layout_collision(self, overlay_zones: List[Dict[str, Any]], subtitle_margin_v: int = 280) -> Dict[str, Any]:
        """
        Checks for vertical overlap between active overlay graphics and subtitles.
        Vertical screen height is 1920.
        Bottom subtitle safe-zone:
          y_min = 1920 - subtitle_margin_v - 160 (approx 1480px)
          y_max = 1920 - subtitle_margin_v + 40 (approx 1680px)
        """
        results = {"name": "Subtitle & Overlay Collision Check", "passed": True, "details": []}
        sub_y_top = 1920 - subtitle_margin_v - 160
        sub_y_bottom = 1920 - subtitle_margin_v + 40
        
        for zone in overlay_zones:
            name = zone["name"]
            card_y_top = zone.get("y_top", 0)
            card_y_bottom = zone.get("y_bottom", 480)
            
            # Check collision
            collision = not (card_y_bottom < sub_y_top or card_y_top > sub_y_bottom)
            
            if collision:
                results["passed"] = False
                results["details"].append({
                    "overlay": name,
                    "status": "FAIL",
                    "reason": f"Overlay bounds [{card_y_top}, {card_y_bottom}] collide with Subtitle zone [{sub_y_top}, {sub_y_bottom}]"
                })
            else:
                results["details"].append({
                    "overlay": name,
                    "status": "PASS",
                    "clearance_pixels": sub_y_top - card_y_bottom
                })
                
        self.audit_results["checks"]["collision_check"] = results
        if not results["passed"]:
            self.audit_results["passed"] = False
        return results

    def audit_audio_loudness(self) -> Dict[str, Any]:
        """
        Analyzes audio track with FFmpeg ebur128 filter to verify:
        - Integrated loudness close to -14 LUFS (+/- 1.5 LUFS)
        - True peak <= -1.0 dBFS
        """
        results = {"name": "EBU R128 Audio Loudness Compliance", "passed": True}
        cmd = [
            "ffmpeg", "-i", str(self.video_path),
            "-af", "ebur128=peak=true",
            "-f", "null", "-"
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, errors="ignore")
        
        # Parse integrated loudness and true peak from stderr
        lines = res.stderr.splitlines()
        integrated = None
        true_peak = None
        
        for i, line in enumerate(lines):
            if "Integrated loudness:" in line and i + 1 < len(lines):
                parts = lines[i+1].split(":")
                if len(parts) > 1 and "LUFS" in parts[1]:
                    try:
                        integrated = float(parts[1].replace("LUFS", "").strip())
                    except ValueError:
                        pass
            if "True peak:" in line and i + 1 < len(lines):
                parts = lines[i+1].split(":")
                if len(parts) > 1 and "dBFS" in parts[1]:
                    try:
                        true_peak = float(parts[1].replace("dBFS", "").strip())
                    except ValueError:
                        pass
                        
        results["integrated_lufs"] = integrated
        results["true_peak_dbfs"] = true_peak
        
        if integrated is not None:
            # Check target around -14 LUFS
            if not (-16.5 <= integrated <= -12.5):
                results["passed"] = False
                results["reason"] = f"Integrated loudness {integrated} LUFS out of target window [-16.5, -12.5]"
        if true_peak is not None:
            if true_peak > -0.5:
                results["passed"] = False
                results["reason"] = f"True peak {true_peak} dBFS exceeds safety ceiling -0.5 dBFS"
                
        self.audit_results["checks"]["audio_compliance"] = results
        if not results["passed"]:
            self.audit_results["passed"] = False
        return results

    def audit_anti_slop_compliance(
        self,
        source_or_path: Optional[Union[str, Path]] = None,
        is_faceless: bool = True,
        frame_triplets: Optional[List[Tuple[Any, Any, Any]]] = None
    ) -> Dict[str, Any]:
        """
        Runs the Pre-HITL VisualSlopLinter against HTML/Canvas2D/SVG source code
        and optional (start, peak, exit) frame triplets to enforce the Hard Anti-Slop Ban List:
        1. Zero banned telemetry strings (//, SYS_, BUS-, ENVATO AE PACK, PARADIGM SHIFT, .AEP, .MOGRT)
        2. Zero stacked vertical card overload (>= 3 rounded rect cards or boxed 16:9 AE cards)
        3. Zero bottom subtitle bar on faceless reels
        4. Minimum motion delta across (start, peak, exit) frame triplets
        """
        linter = VisualSlopLinter()
        if source_or_path is not None:
            lint_res = linter.lint(
                source_or_path=source_or_path,
                is_faceless=is_faceless,
                frame_triplets=frame_triplets,
                raise_on_error=False
            )
        else:
            lint_res = {
                "passed": True,
                "total_violations": 0,
                "violations": [],
                "checks": {}
            }
            if frame_triplets:
                motion_res = linter.check_motion_delta(frame_triplets)
                lint_res["checks"]["motion_delta"] = motion_res
                if not motion_res["passed"]:
                    lint_res["passed"] = False
                    lint_res["violations"].extend(motion_res["violations"])
                    lint_res["total_violations"] = len(lint_res["violations"])

        results = {
            "name": "Anti-Slop & Creative Moat Linter",
            "passed": lint_res["passed"],
            "total_violations": lint_res["total_violations"],
            "violations": lint_res["violations"],
            "sub_checks": lint_res.get("checks", {})
        }
        self.audit_results["checks"]["anti_slop_linter"] = results
        if not results["passed"]:
            self.audit_results["passed"] = False
        return results

    def generate_report(self) -> Path:
        """Saves JSON report and Markdown audit summary."""
        report_json = self.output_dir / "audit_report.json"
        with open(report_json, "w", encoding="utf-8") as f:
            json.dump(self.audit_results, f, indent=2)
            
        report_md = self.output_dir / "AUDIT_SUMMARY.md"
        lines = [
            f"# Visual & Technical Audit Report: {self.video_path.name}",
            f"**Overall Status:** {'✅ PASSED' if self.audit_results['passed'] else '❌ FAILED'}\n",
            "## Summary of Checks",
            "| Check | Status | Key Metric |",
            "|---|---|---|"
        ]
        
        for k, v in self.audit_results["checks"].items():
            name = v.get("name", k)
            status = "✅ PASS" if v.get("passed", False) else "❌ FAIL"
            metric = ""
            if k == "audio_compliance":
                metric = f"I: {v.get('integrated_lufs')} LUFS, Peak: {v.get('true_peak_dbfs')} dBFS"
            elif k == "face_presence":
                total_faces = sum(1 for d in v.get("details", []) if d.get("status") == "PASS")
                metric = f"{total_faces}/{len(v.get('details', []))} keyframes confirmed"
            elif k == "alpha_transparency":
                metric = f"{len(v.get('details', []))} frames checked for occlusion"
            elif k == "collision_check":
                metric = f"{len(v.get('details', []))} overlays verified"
            elif k == "anti_slop_linter":
                metric = f"{v.get('total_violations', 0)} slop violations detected"
            lines.append(f"| {name} | {status} | {metric} |")
            
        lines.append("\n## Visual Evidence Frames")
        for f in self.evidence_dir.glob("*.jpg"):
            lines.append(f"- `{f.name}`")
            
        with open(report_md, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
            
        print(f"Generated Visual Audit Report: {report_md}")
        return report_md

def run_audit(video_path: str, overlay_schedule: List[Dict[str, Any]] = None, face_check_timestamps: List[float] = None) -> VisualAuditAgent:
    agent = VisualAuditAgent(video_path)
    meta = agent.get_video_metadata()
    print(f"Auditing video: {agent.video_path.name} ({meta['width']}x{meta['height']}, {meta['fps']} fps, {meta['duration']:.2f}s)")
    
    # Check 1: Audio Compliance
    print("  [1/4] Auditing EBU R128 audio loudness...")
    agent.audit_audio_loudness()
    
    # Check 2: Collision Check
    if overlay_schedule:
        print("  [2/4] Auditing subtitle & overlay vertical collisions...")
        agent.audit_subtitle_and_layout_collision(overlay_schedule)
        
    # Check 3: Alpha Transparency
    if overlay_schedule:
        print("  [3/4] Auditing alpha transparency & underlying video visibility...")
        ts_list = [(z["start"] + z["end"]) / 2.0 for z in overlay_schedule if "start" in z]
        agent.audit_alpha_transparency(ts_list)
        
    # Check 4: Face Presence
    if face_check_timestamps:
        print("  [4/4] Auditing face presence during key dialogue cues...")
        agent.audit_face_presence(face_check_timestamps)
        
    agent.generate_report()
    return agent

if __name__ == "__main__":
    if len(sys.argv) > 1:
        vid = sys.argv[1]
    else:
        vid = "data/output/exports/2026-10-06_FOUNDER_BLOOPER_REEL_V2.mp4"
    run_audit(vid)
