"""RPM package detection for Fedora/RHEL-based systems."""

import subprocess
import json
from typing import List, Dict, Any


def detect_rpm_packages() -> List[Dict[str, Any]]:
    """
    Detect installed RPM packages using rpm command.
    Returns list of dicts with package information.
    """
    # Query format: name, version, release, arch, size, summary,
    # install time, vendor, source RPM
    query_format = (
        '%{NAME}\\t%{VERSION}\\t%{RELEASE}\\t%{ARCH}\\t'
        '%{SIZE}\\t%{SUMMARY}\\t%{INSTALLTIME}\\t%{VENDOR}\\t%{SOURCERPM}\\n'
    )
    
    try:
        result = subprocess.run(
            ['rpm', '-qa', '--queryformat', query_format],
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if result.returncode != 0:
            print(f"rpm command failed: {result.stderr}", file=__import__('sys').stderr)
            return []
        
        packages = []
        for line in result.stdout.strip().split('\n'):
            if not line:
                continue
            parts = line.split('\t')
            if len(parts) >= 8:
                name, version, release, arch, size_str, summary, install_time, vendor = parts[:8]
                source_rpm = parts[8] if len(parts) > 8 else ''
                
                # Parse size (in bytes)
                try:
                    size = int(size_str) if size_str.isdigit() else 0
                except ValueError:
                    size = 0
                
                # Parse install time
                try:
                    install_time_int = int(install_time) if install_time.isdigit() else 0
                except ValueError:
                    install_time_int = 0
                
                packages.append({
                    'id': f"rpm:{name}",
                    'name': name,
                    'version': version,
                    'release': release,
                    'arch': arch,
                    'size': size,
                    'summary': summary if summary != '(none)' else '',
                    'install_time': install_time_int,
                    'vendor': vendor if vendor != '(none)' else '',
                    'source_rpm': source_rpm if source_rpm != '(none)' else '',
                    'source': 'rpm',
                    'package_id': name,
                })
        
        return packages
    
    except subprocess.TimeoutExpired:
        print("rpm command timed out", file=__import__('sys').stderr)
        return []
    except Exception as e:
        print(f"Error detecting RPM packages: {e}", file=__import__('sys').stderr)
        return []


def get_rpm_package_details(package_name: str) -> Dict[str, Any]:
    """Get detailed information for a specific RPM package."""
    query_format = (
        '%{NAME}\\t%{VERSION}\\t%{RELEASE}\\t%{ARCH}\\t'
        '%{SIZE}\\t%{SUMMARY}\\t%{DESCRIPTION}\\t%{URL}\\t'
        '%{LICENSE}\\t%{VENDOR}\\t%{INSTALLTIME}\\t%{BUILDTIME}\\n'
    )
    
    try:
        result = subprocess.run(
            ['rpm', '-q', '--queryformat', query_format, package_name],
            capture_output=True,
            text=True,
            timeout=10
        )
        
        if result.returncode != 0:
            return {}
        
        parts = result.stdout.strip().split('\t')
        if len(parts) >= 11:
            return {
                'name': parts[0],
                'version': parts[1],
                'release': parts[2],
                'arch': parts[3],
                'size': int(parts[4]) if parts[4].isdigit() else 0,
                'summary': parts[5] if parts[5] != '(none)' else '',
                'description': parts[6] if parts[6] != '(none)' else '',
                'url': parts[7] if parts[7] != '(none)' else '',
                'license': parts[8] if parts[8] != '(none)' else '',
                'vendor': parts[9] if parts[9] != '(none)' else '',
                'install_time': int(parts[10]) if parts[10].isdigit() else 0,
                'build_time': int(parts[11]) if len(parts) > 11 and parts[11].isdigit() else 0,
            }
        return {}
    
    except Exception as e:
        print(f"Error getting RPM details for {package_name}: {e}", file=__import__('sys').stderr)
        return {}


def get_rpm_files(package_name: str) -> List[str]:
    """Get list of files installed by an RPM package."""
    try:
        result = subprocess.run(
            ['rpm', '-ql', package_name],
            capture_output=True,
            text=True,
            timeout=10
        )
        
        if result.returncode != 0:
            return []
        
        return [line for line in result.stdout.strip().split('\n') if line]
    
    except Exception as e:
        print(f"Error getting RPM files for {package_name}: {e}", file=__import__('sys').stderr)
        return []