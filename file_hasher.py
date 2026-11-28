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

def save_hash(file_hash, hash_file):

    with open(hash_file, "w") as file:
        file.write(file_hash)


    print("Original hash saved successfully!")

def verify_integrity(file_hash, hash_file):
    try:
        with open(hash_file, "r") as file:
            original_hash = file.read().strip()

        if original_hash == file_hash:
            print("INTEGRITY VERIFIED!")

        else:
            print("WARNING: FILE MODIFIED!")

    except FileNotFoundError:
        print("Original hash not found. Register the file first.")



def main():

    print("===== FILEGUARD =====")
    print("1. Calculate SHA-256")
    print("2. Register file")
    print("3. Verify file integrity")

    choice = input("Enter your choice: ")

    file_path = input("Enter file path: ")

    if not os.path.isfile(file_path):
        print("Invalid file path!")
        return

    file_hash = calculate_sha256(file_path)

    if not file_hash:
        return

    hash_file = file_path + ".sha256"

    if choice == "1":
        print("SHA-256 Hash:", file_hash)

    elif choice == "2":
        save_hash(file_hash, hash_file)

    elif choice == "3":
        verify_integrity(file_hash, hash_file)

    else:
        print("Invalid choice!")


if __name__ == "__main__":
    main()
