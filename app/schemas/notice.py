from pydantic import BaseModel


class DocumentsMoney(BaseModel):
    passport: bool = False
    driver_license: bool = False
    inssurance: bool = False
    tickets_confirmation: bool = False
    money: bool = False
    card: bool = False


class AidKitProtection(BaseModel):
    pills: bool = False
    bands: bool = False
    callouse_bands: bool = False
    firs_aid: bool = False
    spf: bool = False
    lip_balm: bool = False
    sun_glasses: bool = False


class Technic(BaseModel):
    phone: bool = False
    charger: bool = False
    powerbank: bool = False
    camera: bool = False
    headphones: bool = False
    socket_adapter: bool = False


class Clothes(BaseModel):
    thermo: bool = False
    socks: bool = False
    hat: bool = False
    light_jacket: bool = False
    warm_pants: bool = False
    ski_jacket: bool = False
    ski_pants: bool = False
    gloves: bool = False
    extra_gloves: bool = False
    helmet: bool = False
    ski_mask: bool = False
    extra_lens: bool = False
    shoes: bool = False
    comf_clothes: bool = False
    swimm_stuff: bool = False


class Equipment(BaseModel):
    ski_snowboard: bool = False
    boots: bool = False
    sticks: bool = False
    equipment_case: bool = False
    backpack: bool = False
    care_equipment: bool = False


class Lifehacks(BaseModel):
    buff_not_scarf: bool = False
    extra_gloves: bool = False
    thermos: bool = False
    warm_insoles: bool = False
    long_charger: bool = False
    plastik_bag: bool = False
    room_number: bool = False
    no_test_drive: bool = False
    expiration_date: bool = False
    forecast: bool = False
    save_tickets: bool = False
    download_map: bool = False
    charge_technic: bool = False


class NoticePdfPayload(BaseModel):
    documents_money: DocumentsMoney
    aidKit_protection: AidKitProtection
    technic: Technic
    clothes: Clothes
    equipment: Equipment
    lifehacks: Lifehacks
