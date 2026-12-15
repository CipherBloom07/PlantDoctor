"""Strict sync request contracts. No photo, GPS, credentials or owner fields accepted."""
from datetime import date, datetime, timezone
from typing import Annotated, Literal, Union
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

Name=Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=80)]
Location=Annotated[str,StringConstraints(strip_whitespace=True,max_length=160)]
Notes=Annotated[str,StringConstraints(strip_whitespace=True,max_length=1000)]
Kind=Literal["farm","field","activity"]
Crop=Literal["maize","tomato","beans","potato","cabbage","other","unspecified"]
Activity=Literal["planting","irrigation","fertiliser","pest_observation","disease_observation","weeding","harvest","other"]
class StrictModel(BaseModel):
    model_config=ConfigDict(extra="forbid",allow_inf_nan=False)
class Farm(StrictModel):
    name:Name
    location:Location=""
class FieldRecord(StrictModel):
    farm_id:UUID
    name:Name
    area_ha:Annotated[float,Field(gt=0,le=1000000,strict=True)]|None=None
class ActivityRecord(StrictModel):
    field_id:UUID
    activity_kind:Activity
    crop_id:Crop
    event_date:date
    notes:Notes=""
    @field_validator("event_date")
    @classmethod
    def valid_date(cls,value):
        if not date(1900,1,1)<=value<=datetime.now(timezone.utc).date():
            raise ValueError("Invalid activity date")
        return value
class MutationBase(StrictModel):
    mutation_id:UUID
    record_id:UUID
    base_revision:Annotated[int,Field(strict=True,ge=0,le=2**53-1)]
class FarmMutation(MutationBase):
    kind:Literal["farm"]
    payload:Farm
class FieldMutation(MutationBase):
    kind:Literal["field"]
    payload:FieldRecord
class ActivityMutation(MutationBase):
    kind:Literal["activity"]
    payload:ActivityRecord
Mutation=Annotated[Union[FarmMutation,FieldMutation,ActivityMutation],Field(discriminator="kind")]
class PushRequest(StrictModel):
    changes:Annotated[list[Mutation],Field(min_length=1,max_length=50)]
