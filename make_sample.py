from pathlib import Path

if __name__ == '__main__':
    sample = Path("sample-256MiB.bin")
    with sample.open("xb") as f:
        body = bytes(range(256)) * 4095
        for i in range(256):
            f.write(i.to_bytes(256, "little") + body)
    print("Created a 256 MiB sample in the current folder.")
