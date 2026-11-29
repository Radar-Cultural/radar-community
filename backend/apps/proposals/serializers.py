from collections.abc import Mapping

from rest_framework import serializers

from .models import Proposal


class StrictInput(serializers.Serializer):
    def to_internal_value(self, data):
        if isinstance(data, Mapping) and (unknown := set(data) - set(self.fields)):
            raise serializers.ValidationError(
                {key: 'Campo no admitido.' for key in sorted(unknown)}
            )
        return super().to_internal_value(data)


class ProposalInput(StrictInput):
    kind = serializers.ChoiceField(choices=Proposal.KIND_CHOICES)
    title = serializers.CharField(max_length=180, allow_blank=False)
    body = serializers.CharField(max_length=6000, allow_blank=False)
    links = serializers.ListField(
        child=serializers.CharField(max_length=500), max_length=5, required=False
    )


class SubmitInput(StrictInput):
    confirms_publication = serializers.BooleanField()
    confirms_conduct = serializers.BooleanField()

    def validate(self, attrs):
        # JSON booleans are deliberate consent, not truthy strings or integers.
        if any(self.initial_data.get(key) is not True for key in attrs):
            raise serializers.ValidationError('Confirma ambas condiciones con valores booleanos.')
        return attrs


class DecisionInput(StrictInput):
    action = serializers.ChoiceField(choices=('publish', 'return_to_draft', 'withdraw'))
    reason = serializers.CharField(min_length=10, max_length=2000)
    github_issue_url = serializers.CharField(max_length=500, allow_null=True, required=False)


def public_data(proposal):
    return {
        'id': str(proposal.pk),
        'kind': proposal.kind,
        'title': proposal.title,
        'body': proposal.body,
        'links': proposal.links,
        'state': proposal.state,
        'github_issue_url': proposal.github_issue_url or None,
        'published_at': proposal.published_at,
        'updated_at': proposal.updated_at,
    }


def own_data(proposal):
    return {
        **public_data(proposal),
        'created_at': proposal.created_at,
        'submitted_at': proposal.submitted_at,
        'withdrawn_at': proposal.withdrawn_at,
    }


def editorial_data(proposal):
    return {
        **own_data(proposal),
        'transition_history': [
            {
                'action': item.action,
                'previous_state': item.previous_state,
                'new_state': item.new_state,
                'reason': item.reason,
                'created_at': item.created_at,
            }
            for item in proposal.transitions.order_by('-created_at', '-pk')[:50]
        ],
    }
