"""
Log management service - cleanup and archiving
"""
import os
import gzip
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from sqlalchemy import and_
from server.utils.database import SessionLocal
from server.models.system_log import SystemLog
from server.models.prediction import Prediction

def archive_logs(days_to_archive=30, archive_dir='archives', delete_after_days=90):
    """
    Archive old logs and delete very old ones
    
    Args:
        days_to_archive: Archive logs older than this many days
        archive_dir: Directory to store archives
        delete_after_days: Delete archives older than this many days
    """
    db = SessionLocal()
    try:
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=days_to_archive)
        delete_date = datetime.now(timezone.utc) - timedelta(days=delete_after_days)
        
        # Archive system logs
        logs_to_archive = db.query(SystemLog).filter(
            SystemLog.created_at < cutoff_date
        ).all()
        
        if logs_to_archive:
            archive_path = Path(archive_dir) / 'system_logs'
            archive_path.mkdir(parents=True, exist_ok=True)
            
            # Group by date for archiving
            logs_by_date = {}
            for log in logs_to_archive:
                date_key = log.created_at.date().isoformat()
                if date_key not in logs_by_date:
                    logs_by_date[date_key] = []
                logs_by_date[date_key].append(log)
            
            # Archive each date's logs
            for date_key, logs in logs_by_date.items():
                archive_file = archive_path / f"system_logs_{date_key}.txt.gz"
                with gzip.open(archive_file, 'wt') as f:
                    for log in logs:
                        f.write(f"{log.created_at.isoformat()} [{log.level}] {log.message}\n")
                
                # Delete archived logs from database
                log_ids = [log.id for log in logs]
                db.query(SystemLog).filter(SystemLog.id.in_(log_ids)).delete(synchronize_session=False)
            
            db.commit()
        
        # Archive predictions
        predictions_to_archive = db.query(Prediction).filter(
            Prediction.created_at < cutoff_date
        ).all()
        
        if predictions_to_archive:
            archive_path = Path(archive_dir) / 'predictions'
            archive_path.mkdir(parents=True, exist_ok=True)
            
            # Group by date
            preds_by_date = {}
            for pred in predictions_to_archive:
                date_key = pred.created_at.date().isoformat()
                if date_key not in preds_by_date:
                    preds_by_date[date_key] = []
                preds_by_date[date_key].append(pred)
            
            # Archive each date's predictions
            for date_key, preds in preds_by_date.items():
                archive_file = archive_path / f"predictions_{date_key}.json.gz"
                import json
                with gzip.open(archive_file, 'wt') as f:
                    json.dump([p.to_dict() for p in preds], f)
                
                # Delete archived predictions from database
                pred_ids = [p.id for p in preds]
                db.query(Prediction).filter(Prediction.id.in_(pred_ids)).delete(synchronize_session=False)
            
            db.commit()
        
        # Delete very old archives
        archive_base = Path(archive_dir)
        if archive_base.exists():
            for archive_file in archive_base.rglob('*.gz'):
                file_time = datetime.fromtimestamp(archive_file.stat().st_mtime, tz=timezone.utc)
                if file_time < delete_date:
                    archive_file.unlink()
        
    except Exception as e:
        db.rollback()
        raise e
    finally:
        db.close()

def cleanup_old_logs(days_to_keep=30):
    """
    Simple cleanup - delete logs older than specified days
    
    Args:
        days_to_keep: Keep logs from last N days
    """
    db = SessionLocal()
    try:
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=days_to_keep)
        
        # Delete old system logs
        deleted_logs = db.query(SystemLog).filter(
            SystemLog.created_at < cutoff_date
        ).delete(synchronize_session=False)
        
        # Delete old predictions
        deleted_predictions = db.query(Prediction).filter(
            Prediction.created_at < cutoff_date
        ).delete(synchronize_session=False)
        
        db.commit()
        
        return {
            'deleted_logs': deleted_logs,
            'deleted_predictions': deleted_predictions,
            'cutoff_date': cutoff_date.isoformat()
        }
    except Exception as e:
        db.rollback()
        raise e
    finally:
        db.close()

def get_log_stats():
    """Get statistics about logs"""
    db = SessionLocal()
    try:
        total_logs = db.query(SystemLog).count()
        total_predictions = db.query(Prediction).count()
        
        oldest_log = db.query(SystemLog).order_by(SystemLog.created_at.asc()).first()
        newest_log = db.query(SystemLog).order_by(SystemLog.created_at.desc()).first()
        
        return {
            'total_logs': total_logs,
            'total_predictions': total_predictions,
            'oldest_log_date': oldest_log.created_at.isoformat() if oldest_log else None,
            'newest_log_date': newest_log.created_at.isoformat() if newest_log else None
        }
    finally:
        db.close()





