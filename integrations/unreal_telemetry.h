#pragma once

#include "CoreMinimal.h"
#include "Http.h"
#include "Dom/JsonObject.h"
#include "Serialization/JsonSerializer.h"

// Minimal Unreal Engine (C++) HTTP batch sender for lite-telemetry ingestion endpoints.
class FLiteTelemetrySender
{
public:
    static void SendEventBatch(
        const FString& EndpointUrl,
        const FString& AppVersion,
        const FString& UserId,
        const FString& EventName,
        int64 UnixTimestamp)
    {
        TSharedRef<FJsonObject> EventObj = MakeShared<FJsonObject>();
        EventObj->SetStringField(TEXT("user_id"), UserId);
        EventObj->SetStringField(TEXT("event_name"), EventName);
        EventObj->SetNumberField(TEXT("timestamp"), static_cast<double>(UnixTimestamp));
        EventObj->SetObjectField(TEXT("props"), MakeShared<FJsonObject>());

        TArray<TSharedPtr<FJsonValue>> EventsArray;
        EventsArray.Add(MakeShared<FJsonValueObject>(EventObj));

        TSharedRef<FJsonObject> RootObj = MakeShared<FJsonObject>();
        RootObj->SetStringField(TEXT("platform"), TEXT("unreal"));
        RootObj->SetStringField(TEXT("app_version"), AppVersion);
        RootObj->SetNumberField(TEXT("sent_at"), static_cast<double>(FDateTime::UtcNow().ToUnixTimestamp()));
        RootObj->SetArrayField(TEXT("events"), EventsArray);

        FString OutputString;
        TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&OutputString);
        FJsonSerializer::Serialize(RootObj, Writer);

        TSharedRef<IHttpRequest, ESPMode::ThreadSafe> Request = FHttpModule::Get().CreateRequest();
        Request->SetURL(EndpointUrl);
        Request->SetVerb(TEXT("POST"));
        Request->SetHeader(TEXT("Content-Type"), TEXT("application/json"));
        Request->SetContentAsString(OutputString);
        Request->ProcessRequest();
    }
};
