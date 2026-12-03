"""Flatpak application detection."""

import subprocess
import json
from typing import List, Dict, Any


def detect_flatpak_apps() -> List[Dict[str, Any]]:
    """
    Detect installed Flatpak applications.
    Returns list of dicts with application information.
    """
    try:
        # Get list of installed applications with details
        result = subprocess.run(
            ['flatpak', 'list', '--app', '--columns=application,name,version,branch,origin,installation,ref'],
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if result.returncode != 0:
            print(f"flatpak list failed: {result.stderr}", file=__import__('sys').stderr)
            return []
        
        apps = []
        lines = result.stdout.strip().split('\n')
        if not lines or not lines[0].strip():
            return []

        # `--columns` output has no header, but accept one if a future
        # flatpak version prints it.
        for line in lines:
            if not line.strip():
                continue
            parts = line.split('\t')
            if parts[0].strip().lower() == 'application':
                continue
            if len(parts) >= 6:
                app_id, name, version, branch, origin, installation = parts[:6]
                
                # Get more details for this app
                details = get_flatpak_details(app_id)
                
                apps.append({
                    'id': f"flatpak:{app_id}",
                    'name': name if name else app_id,
                    'version': version if version else '',
                    'branch': branch if branch else 'stable',
                    'origin': origin if origin else '',
                    'installation': installation if installation else 'system',
                    'app_id': app_id,
                    'source': 'flatpak',
                    'package_id': app_id,
                    'size': details.get('size', 0),
                    'summary': details.get('summary', ''),
                    'description': details.get('description', ''),
                    'install_time': 0,  # Flatpak doesn't expose install time easily
                })
        
        return apps
    
    except subprocess.TimeoutExpired:
        print("flatpak command timed out", file=__import__('sys').stderr)
        return []
    except Exception as e:
        print(f"Error detecting Flatpak apps: {e}", file=__import__('sys').stderr)
        return []


def get_flatpak_details(app_id: str) -> Dict[str, Any]:
    """Get detailed information for a specific Flatpak application."""
    try:
        # Get info for the app
        result = subprocess.run(
            ['flatpak', 'info', app_id],
            capture_output=True,
            text=True,
            timeout=10
        )
        
        details = {}
        if result.returncode == 0:
            for line in result.stdout.strip().split('\n'):
                if ':' in line:
                    key, value = line.split(':', 1)
                    key = key.strip().lower().replace(' ', '_')
                    value = value.strip()
                    details[key] = value
        
        # Parse size if available. `flatpak info` calls it "Installed Size".
        size_str = details.get('installed_size', details.get('size', '0'))
        try:
            # Handle sizes like "123.4 MB" or "1.2 GB"
            if 'MB' in size_str:
                details['size'] = int(float(size_str.replace('MB', '').strip()) * 1024 * 1024)
            elif 'GB' in size_str:
                details['size'] = int(float(size_str.replace('GB', '').strip()) * 1024 * 1024 * 1024)
            elif 'KB' in size_str:
                details['size'] = int(float(size_str.replace('KB', '').strip()) * 1024)
            else:
                details['size'] = int(size_str)
        except (ValueError, AttributeError):
            details['size'] = 0
        
        return {
            'size': details.get('size', 0),
            'summary': details.get('summary', ''),
            'description': details.get('description', ''),
            'license': details.get('license', ''),
            'url': details.get('website', '') or details.get('url', ''),
        }
    
    except Exception as e:
        print(f"Error getting Flatpak details for {app_id}: {e}", file=__import__('sys').stderr)
        return {}


def get_flatpak_files(app_id: str) -> List[str]:
    """Get list of files for a Flatpak application (exports)."""
    try:
        result = subprocess.run(
            ['flatpak', 'info', '--show-location', app_id],
            capture_output=True,
            text=True,
            timeout=10
        )
        
        if result.returncode != 0:
            return []
        
        # This returns the install location, not individual files
        # For actual files, we'd need to scan the directory
        location = result.stdout.strip()
        return [location] if location else []
    
    except Exception as e:
        print(f"Error getting Flatpak files for {app_id}: {e}", file=__import__('sys').stderr)
        return []


def uninstall_flatpak(app_id: str, installation: str = 'system') -> bool:
    """Uninstall a Flatpak application."""
    try:
        cmd = ['flatpak', 'uninstall', '--noninteractive']
        if installation == 'user':
            cmd.append('--user')
        else:
            cmd.append('--system')
        cmd.append(app_id)
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        return result.returncode == 0
    
    except Exception as e:
        print(f"Error uninstalling Flatpak {app_id}: {e}", file=__import__('sys').stderr)
        return False