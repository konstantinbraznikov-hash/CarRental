from pathlib import Path
from rental.gui import main
if __name__ == '__main__':
    main(Path(__file__).with_name('rental.db'))
