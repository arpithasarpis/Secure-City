"""
Training dataset and keyword dictionaries for Secure City NLP Categorization Engine.
"""

TRAINING_DATA = [
    # Law & Order - Theft
    ("My bicycle was stolen outside the metro station last evening", "Theft", "Law and Order", "Police"),
    ("Someone stole my wallet from my backpack on the bus", "Theft", "Law and Order", "Police"),
    ("My mobile phone was snatched while I was walking home", "Theft", "Law and Order", "Police"),
    ("Car battery and stereo were stolen from the parked vehicle", "Theft", "Law and Order", "Police"),
    ("Pickpocketing incident reported at the busy market square", "Theft", "Law and Order", "Police"),
    ("Locker broke open and gold jewelry is missing from home", "Theft", "Law and Order", "Police"),
    ("Laptop missing from office desk during lunch break", "Theft", "Law and Order", "Police"),
    ("Two wheeler vehicle theft reported in apartment parking", "Theft", "Law and Order", "Police"),
    
    # Law & Order - Robbery
    ("Someone attempted to rob our shop with a knife last night", "Robbery", "Law and Order", "Police"),
    ("Armed robbers entered the bank and looted cash", "Robbery", "Law and Order", "Police"),
    ("House burglary and robbery took place when we were away", "Robbery", "Law and Order", "Police"),
    ("Looting and violent robbery reported at convenience store", "Robbery", "Law and Order", "Police"),
    ("Men with weapons threatened the cashier and took money", "Robbery", "Law and Order", "Police"),
    ("Commercial robbery and extortion threat received", "Robbery", "Law and Order", "Police"),

    # Law & Order - Harassment
    ("Group of people making obscene remarks and harassing women near bus stop", "Harassment", "Law and Order", "Police"),
    ("Stalking and continuous harassment by an unknown caller", "Harassment", "Law and Order", "Police"),
    ("Verbal harassment and threats from neighbors", "Harassment", "Law and Order", "Police"),
    ("Eve teasing and intimidation outside the college campus", "Harassment", "Law and Order", "Police"),
    ("Workplace harassment and cyber bullying threats", "Harassment", "Law and Order", "Police"),
    ("Blackmailing and continuous harassment over social media", "Harassment", "Law and Order", "Police"),

    # Law & Order - Accident
    ("Major hit and run car accident occurred on the highway crossing", "Accident", "Law and Order", "Police"),
    ("Two cars collided head on near the traffic signal with injuries", "Accident", "Law and Order", "Police"),
    ("Speeding truck crashed into an auto rickshaw near toll booth", "Accident", "Law and Order", "Police"),
    ("Pedestrian injured by a reckless motorcycle rider", "Accident", "Law and Order", "Police"),
    ("Severe road vehicle collision causing traffic blockage", "Accident", "Law and Order", "Police"),

    # Law & Order - Suspicious Activity
    ("Suspicious unidentified individuals roaming around houses late at night", "Suspicious Activity", "Law and Order", "Police"),
    ("Unattended bag lying unclaimed near the bus terminal", "Suspicious Activity", "Law and Order", "Police"),
    ("Suspicious people inspecting parked cars and door locks", "Suspicious Activity", "Law and Order", "Police"),
    ("Illegal gathering and suspicious substance dealing in alley", "Suspicious Activity", "Law and Order", "Police"),
    ("Strange vehicles parked in secluded area with lights turned off", "Suspicious Activity", "Law and Order", "Police"),

    # Civic - Street Light
    ("Street light has not been working for three days on 4th Main", "Street Light", "Civic", "Panchayat"),
    ("Entire street is pitch dark because the lampposts are faulty", "Street Light", "Civic", "Panchayat"),
    ("Broken lamp fixture and flickering street light pole", "Street Light", "Civic", "Panchayat"),
    ("Need replacement of burnt out bulb on street light #12", "Street Light", "Civic", "Panchayat"),
    ("Street lights remain off all night causing safety concerns", "Street Light", "Civic", "Panchayat"),

    # Civic - Garbage
    ("Huge pile of uncollected garbage rotting on the roadside corner", "Garbage", "Civic", "Panchayat"),
    ("Waste collection van has not visited our street this week", "Garbage", "Civic", "Panchayat"),
    ("Overflowing trash dumpster causing foul smell and health hazard", "Garbage", "Civic", "Panchayat"),
    ("Plastic debris and solid waste dumped near the community park", "Garbage", "Civic", "Panchayat"),
    ("Illegal littering and dumping ground creating mosquito menace", "Garbage", "Civic", "Panchayat"),

    # Civic - Water Supply
    ("There is no water supply in our village for the past two days", "Water Supply", "Civic", "Panchayat"),
    ("Main drinking water pipeline is leaking and contaminated water is coming", "Water Supply", "Civic", "Panchayat"),
    ("Low water pressure in municipal pipeline and erratic timings", "Water Supply", "Civic", "Panchayat"),
    ("Borewell pump in panchayat ward is broken and needs urgent repair", "Water Supply", "Civic", "Panchayat"),
    ("Discolored and muddy tap water supplied to residential colony", "Water Supply", "Civic", "Panchayat"),

    # Civic - Road Maintenance
    ("Huge potholes on the main road causing damage to two wheelers", "Road Maintenance", "Civic", "Panchayat"),
    ("Road surface has completely eroded after recent heavy rains", "Road Maintenance", "Civic", "Panchayat"),
    ("Dangerous trench left open after road digging work", "Road Maintenance", "Civic", "Panchayat"),
    ("Asphalt is broken and speed breaker is improperly constructed", "Road Maintenance", "Civic", "Panchayat"),
    ("Footpath tiles broken and road paving required urgently", "Road Maintenance", "Civic", "Panchayat"),

    # Civic - Drainage
    ("Underground drainage is overflowing and sewage is flooding the road", "Drainage", "Civic", "Panchayat"),
    ("Clogged stormwater drain causing severe waterlogging during rain", "Drainage", "Civic", "Panchayat"),
    ("Manhole cover is broken and open sewage is leaking into gutter", "Drainage", "Civic", "Panchayat"),
    ("Drain blockage causing dirty wastewater to back up into houses", "Drainage", "Civic", "Panchayat"),
    ("Stagnant sewage water in open drain emitting foul odor", "Drainage", "Civic", "Panchayat"),
]

# High-priority domain keywords for rule-enhanced classification
CATEGORY_KEYWORDS = {
    "Theft": ["stolen", "stole", "theft", "thief", "snatch", "snatched", "pickpocket", "missing", "wallet", "bicycle", "bike", "phone", "mobile", "laptop", "vehicle"],
    "Robbery": ["rob", "robbery", "robbed", "robbers", "burglary", "burglar", "loot", "looting", "armed", "extortion", "weapon", "knife", "gun"],
    "Harassment": ["harass", "harassment", "harassing", "stalking", "stalk", "stalker", "threat", "threatening", "threats", "eve teasing", "abuse", "molest", "bullying", "blackmail"],
    "Accident": ["accident", "collision", "collided", "crash", "crashed", "hit and run", "injured", "injury", "reckless driving", "speeding", "overturn"],
    "Suspicious Activity": ["suspicious", "unattended", "stranger", "unclaimed", "loitering", "unidentified", "prowler", "trespassing", "illegal gathering"],
    "Street Light": ["street light", "streetlight", "street lamp", "lamp post", "lamppost", "flickering", "dark road", "light pole", "bulb", "darkness"],
    "Garbage": ["garbage", "trash", "waste", "dump", "dumping", "dustbin", "dumpster", "litter", "debris", "foul smell", "rotting", "uncollected"],
    "Water Supply": ["water", "water supply", "drinking water", "pipeline", "pipe leak", "borewell", "tap water", "water shortage", "water pressure", "tanker", "muddy water"],
    "Road Maintenance": ["road", "pothole", "potholes", "asphalt", "tar", "footpath", "trench", "road damage", "speed breaker", "crater", "digging"],
    "Drainage": ["drain", "drainage", "sewage", "sewer", "gutter", "manhole", "clogged", "overflowing drain", "wastewater", "waterlogging", "stormwater"]
}
