"""Manual diagnostic; run explicitly, never during automated discovery."""

def main():
    import sounddevice as sd


    print("===== AUDIO DEVICES =====")

    devices = sd.query_devices()

    for index, device in enumerate(devices):
        print()
        print("ID:", index)
        print("Name:", device["name"])
        print("Input channels:", device["max_input_channels"])
        print("Output channels:", device["max_output_channels"])


    print()
    print("===== DEFAULT DEVICE =====")
    print(sd.default.device)

if __name__ == "__main__":
    main()
