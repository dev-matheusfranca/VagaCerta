import re
import unicodedata
from collections.abc import AsyncIterator, Sequence
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from catalog import models, schemas
from vagacerta_auth import Claims, require_role

router = APIRouter()


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.sessionmaker() as session:
        yield session


Session = Annotated[AsyncSession, Depends(get_session)]
Admin = Depends(require_role("admin"))
Owner = Annotated[Claims, Depends(require_role("owner"))]
Manager = Annotated[Claims, Depends(require_role("owner", "admin"))]
DETAIL = [selectinload(models.Business.professionals), selectinload(models.Business.services)]
MAX_IMAGE_BYTES = 1024 * 1024


def check_owner(claims: Claims, business_id: UUID) -> None:
    # Cada dono pertence, no Keycloak, ao grupo com o id do seu estabelecimento.
    if "admin" in claims["realm_access"]["roles"]:
        return
    if str(business_id) not in claims.get("businesses", []):
        raise HTTPException(403, "Você não tem acesso a este estabelecimento")


async def get_business_or_404(
    session: AsyncSession, business_id: UUID, **kwargs: Any
) -> models.Business:
    business = await session.get(models.Business, business_id, **kwargs)
    if business is None:
        raise HTTPException(404, "Estabelecimento não encontrado")
    return business


# Caminhos do site: um estabelecimento com um desses endereços ficaria escondido atrás da página.
RESERVED_SLUGS = frozenset(
    {
        "api",
        "auth",
        "mcp",
        "painel",
        "estabelecimentos",
        "agendamentos",
        "ofertas",
        "assistente",
        "termos",
        "privacidade",
    }
)


async def slug_taken(session: AsyncSession, slug: str) -> bool:
    if slug in RESERVED_SLUGS:
        return True
    query = select(models.Business.id).where(models.Business.slug == slug)
    return await session.scalar(query) is not None


async def new_business(session: AsyncSession, data: schemas.BusinessIn) -> models.Business:
    if data.slug:
        if await slug_taken(session, data.slug):
            raise HTTPException(409, "Esse endereço já está em uso")
        slug = data.slug
    else:
        ascii_name = unicodedata.normalize("NFKD", data.name).encode("ascii", "ignore").decode()
        base = re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")[:56] or "negocio"
        slug, suffix = base, 1
        while await slug_taken(session, slug):
            suffix += 1
            slug = f"{base}-{suffix}"
    business = models.Business(**data.model_dump(exclude={"slug"}), slug=slug)
    session.add(business)
    return business


@router.get("/businesses", response_model=list[schemas.Business])
async def list_businesses(session: Session) -> Sequence[models.Business]:
    query = select(models.Business).where(models.Business.active).order_by(models.Business.name)
    return (await session.scalars(query)).all()


@router.post("/businesses", response_model=schemas.Business, status_code=201, dependencies=[Admin])
async def create_business(data: schemas.BusinessIn, session: Session) -> models.Business:
    business = await new_business(session, data)
    await session.commit()
    return business


@router.get("/me/business", response_model=schemas.BusinessDetail)
async def get_my_business(claims: Owner, session: Session) -> models.Business:
    groups = [UUID(group) for group in claims.get("businesses", [])]
    query = select(models.Business).options(*DETAIL)
    business = await session.scalar(
        query.where(or_(models.Business.owner_id == claims["sub"], models.Business.id.in_(groups)))
    )
    if business is None:
        raise HTTPException(404, "Você ainda não tem um estabelecimento")
    return business


@router.post("/me/business", response_model=schemas.BusinessDetail, status_code=201)
async def create_my_business(
    data: schemas.BusinessIn, claims: Owner, request: Request, session: Session
) -> models.Business:
    owned = select(models.Business.id).where(models.Business.owner_id == claims["sub"])
    if claims.get("businesses") or await session.scalar(owned):
        raise HTTPException(409, "Você já tem um estabelecimento")
    business = await new_business(session, data)
    business.owner_id = claims["sub"]
    business.email = data.email or claims.get("email", "")
    business.professionals, business.services = [], []
    await session.flush()
    # O vínculo dono → estabelecimento é o grupo com o id dele, que vai no claim "businesses".
    await request.app.state.keycloak.add_to_new_group(claims["sub"], str(business.id))
    await session.commit()
    return business


@router.get("/businesses/by-slug/{slug}", response_model=schemas.BusinessDetail)
async def get_business_by_slug(slug: str, session: Session) -> models.Business:
    query = select(models.Business).options(*DETAIL).where(models.Business.slug == slug)
    business = await session.scalar(query)
    if business is None:
        raise HTTPException(404, "Estabelecimento não encontrado")
    return business


@router.get("/businesses/{business_id}", response_model=schemas.BusinessDetail)
async def get_business(business_id: UUID, session: Session) -> models.Business:
    return await get_business_or_404(session, business_id, options=DETAIL)


@router.patch("/businesses/{business_id}", response_model=schemas.Business)
async def update_business(
    business_id: UUID, data: schemas.BusinessPatch, claims: Manager, session: Session
) -> models.Business:
    check_owner(claims, business_id)
    business = await get_business_or_404(session, business_id)
    changes = data.model_dump(exclude_none=True)
    if data.slug not in (None, business.slug) and await slug_taken(session, changes["slug"]):
        raise HTTPException(409, "Esse endereço já está em uso")
    for field, value in changes.items():
        setattr(business, field, value)
    await session.commit()
    return business


@router.put(
    "/businesses/{business_id}/active",
    response_model=schemas.Business,
    dependencies=[Depends(require_role("billing"))],
)
async def set_business_active(
    business_id: UUID, data: schemas.Activation, session: Session
) -> models.Business:
    business = await get_business_or_404(session, business_id)
    business.active = data.active
    await session.commit()
    return business


async def get_professional_or_404(
    session: AsyncSession, business_id: UUID, professional_id: UUID
) -> models.Professional:
    professional = await session.get(models.Professional, professional_id)
    if professional is None or professional.business_id != business_id:
        raise HTTPException(404, "Profissional não encontrado")
    return professional


async def get_service_or_404(
    session: AsyncSession, business_id: UUID, service_id: UUID
) -> models.Service:
    service = await session.get(models.Service, service_id)
    if service is None or service.business_id != business_id:
        raise HTTPException(404, "Serviço não encontrado")
    return service


@router.post(
    "/businesses/{business_id}/professionals",
    response_model=schemas.Professional,
    status_code=201,
)
async def create_professional(
    business_id: UUID, data: schemas.ProfessionalIn, claims: Manager, session: Session
) -> models.Professional:
    check_owner(claims, business_id)
    await get_business_or_404(session, business_id)
    professional = models.Professional(
        business_id=business_id,
        name=data.name,
        specialty=data.specialty,
        working_hours=[models.WorkingHours(**hours.model_dump()) for hours in data.working_hours],
    )
    session.add(professional)
    await session.commit()
    return professional


@router.put(
    "/businesses/{business_id}/professionals/{professional_id}",
    response_model=schemas.Professional,
)
async def update_professional(
    business_id: UUID,
    professional_id: UUID,
    data: schemas.ProfessionalIn,
    claims: Manager,
    session: Session,
) -> models.Professional:
    check_owner(claims, business_id)
    professional = await get_professional_or_404(session, business_id, professional_id)
    professional.name = data.name
    professional.specialty = data.specialty
    professional.working_hours = [
        models.WorkingHours(**hours.model_dump()) for hours in data.working_hours
    ]
    await session.commit()
    return professional


@router.delete("/businesses/{business_id}/professionals/{professional_id}", status_code=204)
async def delete_professional(
    business_id: UUID, professional_id: UUID, claims: Manager, session: Session
) -> None:
    check_owner(claims, business_id)
    professional = await get_professional_or_404(session, business_id, professional_id)
    await delete_image(session, professional.photo_id)
    await session.delete(professional)
    await session.commit()


@router.post(
    "/businesses/{business_id}/services",
    response_model=schemas.Service,
    status_code=201,
)
async def create_service(
    business_id: UUID, data: schemas.ServiceIn, claims: Manager, session: Session
) -> models.Service:
    check_owner(claims, business_id)
    await get_business_or_404(session, business_id)
    service = models.Service(business_id=business_id, **data.model_dump())
    session.add(service)
    await session.commit()
    return service


@router.put("/businesses/{business_id}/services/{service_id}", response_model=schemas.Service)
async def update_service(
    business_id: UUID, service_id: UUID, data: schemas.ServiceIn, claims: Manager, session: Session
) -> models.Service:
    check_owner(claims, business_id)
    service = await get_service_or_404(session, business_id, service_id)
    for field, value in data.model_dump().items():
        setattr(service, field, value)
    await session.commit()
    return service


@router.delete("/businesses/{business_id}/services/{service_id}", status_code=204)
async def delete_service(
    business_id: UUID, service_id: UUID, claims: Manager, session: Session
) -> None:
    check_owner(claims, business_id)
    await session.delete(await get_service_or_404(session, business_id, service_id))
    await session.commit()


async def delete_image(session: AsyncSession, image_id: UUID | None) -> None:
    if image_id:
        await session.execute(delete(models.Image).where(models.Image.id == image_id))


async def replace_image(request: Request, session: AsyncSession, old_id: UUID | None) -> UUID:
    data = b""
    async for chunk in request.stream():
        data += chunk
        if len(data) > MAX_IMAGE_BYTES:
            raise HTTPException(413, "A imagem deve ter até 1 MB")
    # O tipo vem do conteúdo, não do cabeçalho que o navegador mandou.
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        content_type = "image/png"
    elif data.startswith(b"\xff\xd8\xff"):
        content_type = "image/jpeg"
    elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        content_type = "image/webp"
    else:
        raise HTTPException(415, "Envie uma imagem PNG, JPEG ou WebP")
    await delete_image(session, old_id)
    image = models.Image(content_type=content_type, data=data)
    session.add(image)
    await session.flush()
    return image.id


@router.get("/images/{image_id}")
async def get_image(image_id: UUID, session: Session) -> Response:
    image = await session.get(models.Image, image_id)
    if image is None:
        raise HTTPException(404, "Imagem não encontrada")
    # Trocar a imagem cria outra com id novo: esta URL nunca muda de conteúdo.
    return Response(
        image.data,
        media_type=image.content_type,
        headers={"Cache-Control": "public, max-age=31536000, immutable"},
    )


@router.put("/businesses/{business_id}/logo", response_model=schemas.Business)
async def put_logo(
    business_id: UUID, request: Request, claims: Manager, session: Session
) -> models.Business:
    check_owner(claims, business_id)
    business = await get_business_or_404(session, business_id)
    business.logo_id = await replace_image(request, session, business.logo_id)
    await session.commit()
    return business


@router.delete("/businesses/{business_id}/logo", status_code=204)
async def delete_logo(business_id: UUID, claims: Manager, session: Session) -> None:
    check_owner(claims, business_id)
    business = await get_business_or_404(session, business_id)
    await delete_image(session, business.logo_id)
    business.logo_id = None
    await session.commit()


@router.put(
    "/businesses/{business_id}/professionals/{professional_id}/photo",
    response_model=schemas.Professional,
)
async def put_photo(
    business_id: UUID, professional_id: UUID, request: Request, claims: Manager, session: Session
) -> models.Professional:
    check_owner(claims, business_id)
    professional = await get_professional_or_404(session, business_id, professional_id)
    professional.photo_id = await replace_image(request, session, professional.photo_id)
    await session.commit()
    return professional


@router.delete("/businesses/{business_id}/professionals/{professional_id}/photo", status_code=204)
async def delete_photo(
    business_id: UUID, professional_id: UUID, claims: Manager, session: Session
) -> None:
    check_owner(claims, business_id)
    professional = await get_professional_or_404(session, business_id, professional_id)
    await delete_image(session, professional.photo_id)
    professional.photo_id = None
    await session.commit()
