"""Validation script to check if the environment is set up correctly."""

import sys
from pathlib import Path


def check_python_version():
    """Check Python version."""
    print("Checking Python version...")
    version = sys.version_info
    if version.major == 3 and version.minor >= 13:
        print(f"  ✓ Python {version.major}.{version.minor}.{version.micro}")
        return True
    else:
        print(f"  ✗ Python {version.major}.{version.minor}.{version.micro} (requires 3.13+)")
        return False


def check_dependencies():
    """Check if required packages are installed."""
    print("\nChecking dependencies...")
    
    packages = {
        'google-api-python-client': 'googleapiclient',
        'google-auth-httplib2': 'google.auth.transport.requests',
        'google-auth-oauthlib': 'google_auth_oauthlib',
        'moviepy': 'moviepy',
        'faster-whisper': 'faster_whisper',
        'tenacity': 'tenacity'
    }
    
    all_good = True
    for package_name, import_name in packages.items():
        try:
            __import__(import_name)
            print(f"  ✓ {package_name}")
        except ImportError:
            print(f"  ✗ {package_name} (run: uv add {package_name})")
            all_good = False
    
    return all_good


def check_ffmpeg():
    """Check if ffmpeg is available."""
    print("\nChecking ffmpeg...")
    import subprocess
    
    try:
        result = subprocess.run(
            ['ffmpeg', '-version'],
            capture_output=True,
            text=True,
            check=True
        )
        version_line = result.stdout.split('\n')[0]
        print(f"  ✓ {version_line}")
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("  ⚠ ffmpeg not found (optional, will use moviepy fallback)")
        print("    Install from: https://ffmpeg.org/download.html")
        return False


def check_credentials():
    """Check if credentials file exists."""
    print("\nChecking credentials...")
    
    creds_path = Path("./credentials/credentials.json")
    if creds_path.exists():
        print(f"  ✓ credentials.json found")
        return True
    else:
        print(f"  ✗ credentials.json not found")
        print(f"    Create at: {creds_path.absolute()}")
        print(f"    See: credentials/README.md")
        return False


def check_directories():
    """Check if required directories exist."""
    print("\nChecking directories...")
    
    dirs = {
        'src': Path('./src'),
        'credentials': Path('./credentials'),
        'temp': Path('./temp'),
        'docs': Path('./docs')
    }
    
    all_good = True
    for name, path in dirs.items():
        if path.exists():
            print(f"  ✓ {name}/")
        else:
            print(f"  ✗ {name}/ (creating...)")
            path.mkdir(parents=True, exist_ok=True)
            all_good = False
    
    return all_good


def check_source_files():
    """Check if source files exist."""
    print("\nChecking source files...")
    
    files = [
        'main.py',
        'src/__init__.py',
        'src/config.py',
        'src/drive_client.py',
        'src/converter.py',
        'src/transcriber.py'
    ]
    
    all_good = True
    for file_path in files:
        path = Path(file_path)
        if path.exists():
            print(f"  ✓ {file_path}")
        else:
            print(f"  ✗ {file_path} (missing)")
            all_good = False
    
    return all_good


def main():
    """Run all checks."""
    print("=" * 60)
    print("MP4 Drive Converter - Environment Validation")
    print("=" * 60)
    
    checks = [
        ("Python Version", check_python_version),
        ("Dependencies", check_dependencies),
        ("FFmpeg", check_ffmpeg),
        ("Credentials", check_credentials),
        ("Directories", check_directories),
        ("Source Files", check_source_files)
    ]
    
    results = []
    for name, check_func in checks:
        result = check_func()
        results.append((name, result))
    
    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    
    critical_passed = all(r[1] for r in results if r[0] not in ["FFmpeg", "Credentials"])
    
    for name, passed in results:
        status = "✓ PASS" if passed else ("⚠ WARN" if name in ["FFmpeg"] else "✗ FAIL")
        print(f"{status:8} {name}")
    
    print("=" * 60)
    
    if not critical_passed:
        print("\n❌ Some critical checks failed. Please fix before running.")
        print("   Run: uv sync")
        return 1
    elif not results[3][1]:  # Credentials check
        print("\n⚠  Setup incomplete. Missing credentials.json")
        print("   See: docs/QUICKSTART.md for setup instructions")
        return 0
    else:
        print("\n✅ Environment is ready!")
        print("\nNext steps:")
        print("  1. Setup credentials (if not done): See credentials/README.md")
        print("  2. Run pipeline:")
        print('     uv run python main.py --folder-name "Your Folder"')
        return 0


if __name__ == '__main__':
    sys.exit(main())
