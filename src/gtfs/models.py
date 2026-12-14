timer = "08:30:00"



def parse_time(t: str) -> int:
    hr, mn, sc = t.split(":")
    return int(hr) * 3600 + int(mn) * 60 + int(sc)

print(parse_time(timer))
