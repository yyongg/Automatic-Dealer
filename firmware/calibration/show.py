"""Print everything calibrated so far, as constants to paste at the top of each file in game/parts/.

    python3 -m calibration.show
"""
from calibration.common import RESULTS, SECTIONS, constants


def main():
    by_file: dict[str, list[str]] = {}
    for section, info in SECTIONS.items():
        by_file.setdefault(info.part_file, []).append(constants(section))
    for part_file, blocks in by_file.items():
        print(f"\n### game/parts/{part_file}\n")
        print("\n\n".join(blocks))
    print(f"\n(from {RESULTS})")


if __name__ == "__main__":
    main()
