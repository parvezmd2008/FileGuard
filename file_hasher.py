import hashlib
import os

def calculate_sha256(file_path):

    sha256_hash = hashlib.sha256()

    try:
        with open(file_path, "rb") as file:

            for byte_block in iter(lambda: file.read(4096), b""):
                sha256_hash.update(byte_block)

        return sha256_hash.hexdigest()


    except FileNotFoundError:
        print("Error: File not found!")
        return None

    except PermissionError:
        print("Error: Permission denied!")
        return None


def main():
    print("==== SHA-256 FILE HASHER ====")

    file_path = input("Enter File path: ")

    if not os.path.isfile(file_path):
        print("Invalid File Path!")
        return


    file_hash = calculate_sha256(file_path)

    if file_hash:
        print("\nFile:", os.path.basename(file_path))
        print("SHA-256 Hash:", file_hash)
        print("\nFile hashing completed successfully!")


if __name__ == "__main__":
    main()