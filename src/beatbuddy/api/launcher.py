import uvicorn
import sys
import os
from beatbuddy.api.main import app

def main():
    # In a frozen bundle, we might need to adjust paths
    port = int(os.environ.get('BEATBUDDY_PORT', 8000))
    print(f'Starting BeatBuddy Backend on port {port}...', file=sys.stderr)
    uvicorn.run(app, host='127.0.0.1', port=port, log_level='info')

if __name__ == '__main__':
    main()
