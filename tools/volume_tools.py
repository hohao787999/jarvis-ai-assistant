from pycaw.pycaw import AudioUtilities


def get_volume():
    try:
        device = AudioUtilities.GetSpeakers()

        volume = device.EndpointVolume

        level = volume.GetMasterVolumeLevelScalar()

        return {
            "success": True,
            "volume": round(level * 100)
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def set_volume(level):
    try:
        level = int(level)

        if level < 0 or level > 100:
            return {
                "success": False,
                "error": "Âm lượng phải từ 0 đến 100."
            }

        device = AudioUtilities.GetSpeakers()

        volume = device.EndpointVolume

        volume.SetMasterVolumeLevelScalar(
            level / 100,
            None
        )

        return {
            "success": True,
            "volume": level
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


if __name__ == "__main__":
    print("CURRENT VOLUME:")
    print(get_volume())

    print("\nSET VOLUME 30:")
    print(set_volume(30))

    print("\nAFTER:")
    print(get_volume())